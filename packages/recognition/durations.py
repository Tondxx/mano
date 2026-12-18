"""Dauer, Pausen und Takte aus Notenbild oder PDF-Glyphen (Stufe 1 der Erkennung).

Einheit: Sechzehntel = 1 (Ganze = 16). Nichts wird still ersetzt: Was nicht sicher
lesbar ist, bekommt duration None bzw. onset None, niedrige confidence und der Takt
wird als unsicher markiert (Regeln A1 und A4 in docs/music/pruefffaelle.md).

Einstieg
--------
annotate(page_image, heads, staves, page=None, scale=3.0, timesig=None) -> dict
    Eingaben genau wie in pipeline.py:
      page_image  Graubild der Seite (uint8), das gelieferte Seitenbild
      heads       Liste dicts mit x, y, staff, optional gap, pitch, head ('s0'|'s1'|'s2'), confidence
                  (Koordinaten in Pixeln des Seitenbilds)
      staves      Liste (center, gap) je System in Seitenpixeln (wie pipeline: bands bzw. 3*c, 3*g);
                  auch 4er-Tupel (center, gap, left, right) werden akzeptiert
      page        nur Vektorweg: pymupdf-Seite; dann werden Dauern direkt aus den Emmentaler-Glyphen
                  (Kopfart, Fähnchen, Balken, Pausen, Punkte) gelesen. Ohne page: Rasterweg aus Pixeln.
      scale       Pixel je PDF-Punkt im Vektorweg (pipeline: 3)
      timesig     (Zähler, Nenner) wenn schon bekannt, sonst Erkennung aus Glyphen bzw. Schätzung
    Ergebnis: dict mit
      notes     je Eingabekopf (gleiche Reihenfolge): index, duration (int|None), dots, voice, confidence,
                stem 'up'|'down'|None, chord (Akkord-ID), bar (Takt im System, 0-basiert), grace, pitch_check
      rests     dicts staff, x, y, duration, voice, confidence, bar, kind
      measures  dicts staff, bar, x0, x1, expected, sums {voice: Summe}, uncertain, reason
      timesig   (n, d) | None, timesig_source 'glyph'|'parameter'|'geschaetzt'|None
      bars      Taktstrich-x je System
      accidentals  erkannte Vorzeichen je System (Vektorweg)
timeline(result_or_notes, staves, rests=None, measures=None, pickup_ok=False) -> dict
    siehe dort.
"""
from collections import defaultdict
import math

import numpy as np

WHOLE = 16
_BASE = {"s0": 16, "s1": 8, "s2": 4}


# ---------------------------------------------------------------- gemeinsame Hilfen

def _norm_staves(staves):
    out = []
    for s in staves:
        out.append((float(s[0]), float(s[1])))
    return out


def _dur(base, flags, dots):
    """Basis (Viertel=4), Zahl der Fähnchen/Balken, Punkte -> Dauer (int) oder None."""
    if base is None:
        return None
    d = base / (2 ** flags)
    d = d * (2 - 0.5 ** dots)
    return int(d) if abs(d - round(d)) < 1e-9 else None


def _staff_of(y, staves):
    return min(range(len(staves)), key=lambda i: abs(y - staves[i][0]))


def _voice_options(events):
    """Kandidaten fuer die Stimmenzuordnung eines Takts: einstimmig oder nach Halsrichtung."""
    opts = [("mono", {id(e): 1 for e in events})]
    if any(e["stem"] == "up" for e in events) or any(e["stem"] == "down" for e in events):
        free = []
        base = {}
        for e in events:
            if e["stem"] == "up":
                base[id(e)] = 1
            elif e["stem"] == "down":
                base[id(e)] = 2
            elif e["kind"] == "rest" and e.get("rest_pos") is not None and abs(e["rest_pos"]) > 0.25 \
                    and not e.get("whole_rest"):
                base[id(e)] = 1 if e["rest_pos"] < 0 else 2
            else:
                free.append(e)
        for combo in range(2 ** min(len(free), 6)):
            v = dict(base)
            for k, e in enumerate(free):
                v[id(e)] = 1 + ((combo >> k) & 1) if k < 6 else 1
            opts.append(("poly", v))
    return opts


def _build_measures(events, bars_by_staff, staves, timesig, first_x_by_staff):
    """events: Kopfgruppen und Pausen mit staff, x, dur(None|int), stem, kind. Liefert measures und
    setzt je Ereignis bar/voice/onset_in_bar. Prueft Summe je Stimme gegen Taktlaenge."""
    measures = []
    by = defaultdict(list)
    for e in events:
        bars = bars_by_staff.get(e["staff"], [])
        e["bar"] = int(sum(1 for b in bars if e["x"] > b))
        by[(e["staff"], e["bar"])].append(e)
    expected = None if timesig is None else timesig[0] * 16 // timesig[1]
    for (si, bar), evs in sorted(by.items()):
        gap = staves[si][1]
        evs.sort(key=lambda e: e["x"])
        for r in evs:
            if r["kind"] == "rest" and r.get("whole_rest") and expected:
                r["dur"] = expected  # Ganzpause = ganzer Takt in jeder Taktart
                r["conf"] = min(r["conf"], 0.9)
        poly = False
        best = None
        for kind, vm in _voice_options(evs):
            for e in evs:
                e["voice"] = vm[id(e)]
            ssum = _sums(evs)
            if expected:
                score = sum(1 for v in ssum.values() if v == expected) * 10 - (len(ssum) - 1) \
                    - sum(1 for v in ssum.values() if v != expected)
            else:
                score = -(len(ssum))
            if kind == "poly" and len(ssum) < 2:
                score -= 100
            if best is None or score > best[0]:
                best = (score, kind, vm)
        for e in evs:
            e["voice"] = best[2][id(e)]
        poly = best[1] == "poly"
        if poly:
            for e in evs:
                if e["stem"] is None and e["kind"] == "head":
                    e["conf"] = min(e["conf"], 0.75)
        bars = bars_by_staff.get(si, [])
        x0 = bars[bar - 1] if bar > 0 else first_x_by_staff.get(si, 0.0)
        x1 = bars[bar] if bar < len(bars) else None
        sums = _sums(evs)
        reasons = []
        unsure = False
        incomplete = any(e["dur"] is None for e in evs)
        if incomplete:
            unsure = True
            reasons.append("Dauer einer Note unklar")
        if expected is None:
            reasons.append("Taktart unbekannt")
            unsure = True
        measures.append(dict(staff=si, bar=bar, x0=float(x0), x1=None if x1 is None else float(x1),
                             expected=expected, sums=sums, uncertain=unsure, reason=reasons, poly=poly, incomplete=incomplete,
                             events=evs))
    return measures


def _sums(evs):
    s = defaultdict(int)
    for e in evs:
        if e["voice"] in (1, 2) and e["dur"] is not None and not e.get("grace"):
            # Akkord nur einmal zaehlen: Kopf-Ereignisse sind schon je Akkord zusammengefasst
            s[e["voice"]] += e["dur"]
    return dict(s)


def _estimate_timesig(measures):
    """Taktlaenge als haeufigste Summe, wenn sie klar dominiert."""
    sums = []
    for m in measures:
        if m["incomplete"]:
            continue
        for v, s in m["sums"].items():
            if s > 0:
                sums.append(s)
    if len(sums) < 3:
        return None
    vals = defaultdict(int)
    for s in sums:
        vals[s] += 1
    best, n = max(vals.items(), key=lambda kv: kv[1])
    if n >= 0.6 * len(sums):
        for num, den in ((4, 4), (3, 4), (2, 4), (6, 8), (3, 8), (2, 2), (9, 8), (12, 8), (5, 4), (3, 2), (6, 4), (2, 8), (1, 4)):
            if num * 16 // den == best and (num * 16) % den == 0:
                return (num, den)
    return None


def _finish(events, measures, timesig, source):
    """Takt-Pruefung gegen Taktlaenge; Ereignisse unsicherer Takte bekommen confidence-Abzug."""
    for m in measures:
        exp = m["expected"]
        evs = m["events"]
        if exp is not None and not m["uncertain"]:
            sums = m["sums"]
            ok = bool(sums) and all(s == exp for s in sums.values())
            if not sums:
                ok = True
            if not ok:
                if all(e["kind"] == "rest" for e in evs) and sums and all(s <= exp for s in sums.values()):
                    pass
                m["uncertain"] = True
                m["reason"].append("Summe %s statt %d" % (
                    ", ".join("Stimme %d: %d" % kv for kv in sorted(sums.items())), exp))
        if m["uncertain"]:
            for e in evs:
                e["conf"] = min(e["conf"], 0.5)
    return measures


def _mark_partials(measures, pickup_ok):
    """Teiltakte (Auftakt, durch Wiederholung geteilter Takt) werden akzeptiert, wenn sich zwei
    Teile zur Taktlaenge ergaenzen oder es der erste Takt im ersten System ist (pickup_ok)."""
    def partial(m):
        if m["expected"] is None or m["incomplete"] or len(m["sums"]) != 1:
            return None
        s = next(iter(m["sums"].values()))
        return s if 0 < s < m["expected"] else None
    units = defaultdict(list)
    for m in measures:
        units[(m["staff"] // 2, m["bar"])].append(m)
    parts = []
    for key, ms in sorted(units.items()):
        ps = [partial(m) for m in ms]
        if all(ps):
            parts.append((ms, max(ps)))
    used = set()
    for i, (ms, a) in enumerate(parts):
        if i in used:
            continue
        for j, (ns, b) in enumerate(parts):
            if j == i or j in used:
                continue
            if a + b == ms[0]["expected"]:
                used.update((i, j))
                for q in ms + ns:
                    q["uncertain"] = False
                    q["pickup"] = True
                    q["reason"] = [r for r in q["reason"] if not r.startswith("Summe")] + ["Teiltakt"]
                    for e in q["events"]:
                        e["conf"] = max(e["conf"], 0.8)
                break
    if pickup_ok:
        first = [m for m in measures if m["bar"] == 0 and m["staff"] < 2]
        for m in first:
            if partial(m) and not m.get("pickup") and not m["incomplete"]:
                m["uncertain"] = False
                m["pickup"] = True
                m["reason"] = [r for r in m["reason"] if not r.startswith("Summe")] + ["Auftakt"]
                for e in m["events"]:
                    e["conf"] = max(e["conf"], 0.8)


# ---------------------------------------------------------------- Vektorweg

def _poly_points(item_list):
    pts = []
    for it in item_list:
        for p in it[1:]:
            if hasattr(p, "x"):
                pts.append((p.x, p.y))
            elif hasattr(p, "x0"):
                pts.extend([(p.x0, p.y0), (p.x1, p.y0), (p.x1, p.y1), (p.x0, p.y1)])
    return pts


def _vector_primitives(page, staffs):
    """Hals-Rechtecke und Balken-Polygone aus den Pfaden der PDF-Seite (in PDF-Punkten)."""
    stems = []
    beams = []
    for it in page.get_drawings():
        if it["type"] not in ("f", "fs"):
            continue
        r = it["rect"]
        kinds = {i[0] for i in it["items"]}
        if "c" in kinds:
            continue
        gap = min(staffs, key=lambda s: abs(s[0] - (r.y0 + r.y1) / 2))[1]
        if r.width > 0.4 * page.rect.width:
            continue
        if r.width < 0.4 * gap and r.height > 1.2 * gap:
            stems.append((float(r.x0 + r.x1) / 2, float(r.y0), float(r.y1)))
        elif r.width > 0.9 * gap:
            pts = _poly_points(it["items"])
            xs = sorted({round(p[0], 2) for p in pts})
            if len(xs) < 2:
                continue
            left = [p[1] for p in pts if abs(p[0] - xs[0]) < 0.05]
            right = [p[1] for p in pts if abs(p[0] - xs[-1]) < 0.05]
            if not left or not right:
                continue
            tl, tr = max(left) - min(left), max(right) - min(right)
            if 0.25 * gap <= tl <= 0.75 * gap and 0.25 * gap <= tr <= 0.75 * gap:
                beams.append((xs[0], xs[-1], (min(left) + max(left)) / 2, (min(right) + max(right)) / 2))
    return stems, beams


def _clean_bars(bars_pt, hg, staffs):
    """Taktstrich-Kandidaten (je System x in Punkten): Rechtecke, die am Rand eines Notenkopfs ansetzen,
    sind Haelse von Systemlaenge und keine Taktstriche; Systemanfangsstrich weg, Doppelstriche vereinen."""
    out = {}
    for i, (c, g, l, r) in enumerate(staffs):
        attach = [h["x"] + 1.18 * h["size"] for h in hg if h["staff"] == i] + \
                 [h["x"] for h in hg if h["staff"] == i]
        merged = []
        for b in bars_pt.get(i, []):
            if b - l < 2.0 * g:
                continue
            if any(abs(b - a) < 0.3 * g for a in attach):
                continue
            if not merged or b - merged[-1] > 1.2 * g:
                merged.append(b)
        out[i] = merged
    return out


def _drop_repeat_dots(dots, bars_pt, staffs):
    """Wiederholungszeichen: zwei Punkte uebereinander (Abstand eine Linie) neben einem Taktstrich oder am
    Systemanfang sind keine Verlaengerungspunkte."""
    keep = []
    for x, y in dots:
        si = min(range(len(staffs)), key=lambda j: abs(y - staffs[j][0]))
        g = staffs[si][1]
        pair = any(abs(x2 - x) < 0.1 * g and 0.8 * g < abs(y2 - y) < 1.2 * g for x2, y2 in dots)
        near = any(abs(b - x) < 1.8 * g for b in bars_pt.get(si, [])) or abs(x - staffs[si][2]) < 3.5 * g
        if not (pair and near):
            keep.append((x, y))
    return keep


def _vector_events(page, heads, staves, scale):
    import vector_score
    layout, _paths = vector_score.layout(page)
    staffs = [(c, g, l, r) for c, g, l, r in layout]
    # Seitenpixel -> Punkte
    S = scale
    stems, beams = _vector_primitives(page, staffs)
    glyph_list = list(vector_score.glyphs(page))
    # Taktstriche wie vector_score.read_page
    paths = [item["rect"] for item in page.get_drawings()]
    bars_pt = {}
    for i, (c, g, l, r) in enumerate(staffs):
        bars = sorted({round((q.x0 + q.x1) / 2, 1) for q in paths if q.width < .32 * g and
                       abs(q.y0 - (c - 2 * g)) < .2 * g and abs(q.height - 4 * g) < .3 * g})
        if not bars:
            bars = sorted({round((q.x0 + q.x1) / 2, 1) for q in paths if q.width < .32 * g and
                           q.y0 <= c - 1.9 * g and q.y1 >= c + 1.9 * g})
        bars_pt[i] = bars
    # Glyphen sortieren
    hg, rest_g, dot_g, flag_g, acc_g, dig_g, ts_g, clef_g = [], [], [], [], [], [], [], []
    for x, y, name, size in glyph_list:
        si = min(range(len(staffs)), key=lambda j: abs(y - staffs[j][0]))
        g = staffs[si][1]
        if name in ("noteheads.s0", "noteheads.s1", "noteheads.s2"):
            hg.append(dict(x=x, y=y, name=name, size=size, staff=si, cx=x + (.94 if name.endswith("s0") else .65) * size))
        elif name.startswith("rests."):
            rest_g.append(dict(x=x, y=y, name=name, size=size, staff=si))
        elif name == "dots.dot":
            dot_g.append((x, y))
        elif name.startswith("flags."):
            flag_g.append((x, y, name, size))
        elif name.startswith("accidentals."):
            acc_g.append((x, y, name, si))
        elif name.startswith("clefs."):
            clef_g.append((x, y, name, si))
        elif name.startswith("timesig.C"):
            ts_g.append((x, y, name, si))
        elif name in _DIGITS and abs(size - g) < 0.35 * g:
            dig_g.append((x, y, _DIGITS[name], si, size))
    bars_pt = _clean_bars(bars_pt, hg, staffs)
    dot_g = _drop_repeat_dots(dot_g, bars_pt, staffs)
    # Taktart
    ts = None
    for x, y, name, si in sorted(ts_g):
        ts = (4, 4) if name == "timesig.C44" else (2, 2) if name == "timesig.C22" else None
        break
    if ts is None:
        ts = _digit_timesig(dig_g, staffs)
    return dict(staffs=staffs, stems=stems, beams=beams, heads=hg, rests=rest_g, dots=dot_g, flags=flag_g,
                acc=acc_g, clefs=clef_g, bars=bars_pt, timesig=ts, scale=S)


_DIGITS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
           "nine": 9, "zero": 0}


def _digit_timesig(digits, staffs):
    """Zwei Ziffern uebereinander am Systemanfang (Zaehler Ursprung auf der Mittellinie, Nenner 2 g tiefer)."""
    best = None
    for x, y, v, si, size in digits:
        c, g = staffs[si][0], staffs[si][1]
        if abs(y - c) < 0.4 * g and x - staffs[si][2] < 14 * g:
            for x2, y2, v2, si2, size2 in digits:
                if si2 == si and abs(x2 - x) < 1.2 * g and abs(y2 - (c + 2 * g)) < 0.4 * g:
                    if best is None or x < best[0]:
                        best = (x, (v, v2))
    if best and best[1][1] in (1, 2, 4, 8, 16) and 1 <= best[1][0] <= 16:
        return best[1]
    return None


def _annotate_vector(heads, staves, page, scale, timesig):
    V = _vector_events(page, heads, staves, scale)
    staffs = V["staffs"]
    n_st = len(staffs)
    # Kopf-Glyphen aus Roh-Daten (ohne Doppelfilter), Stimme pro Glyph
    hg = V["heads"]
    stems = V["stems"]
    beams = V["beams"]
    # Hals je Kopf
    for h in hg:
        c, g = staffs[h["staff"]][0], staffs[h["staff"]][1]
        h["g"] = g
        cands = []
        for k, (sx, y0, y1) in enumerate(stems):
            right = h["x"] + 1.18 * h["size"]
            for side, edge in (("up", right), ("down", h["x"])):
                if abs(sx - (edge - 0.1 * g if side == "up" else edge + 0.1 * g)) < 0.28 * g or \
                        abs(sx - edge) < 0.28 * g:
                    if y0 - 0.5 * g <= h["y"] <= y1 + 0.5 * g and abs(sx - h["cx"]) < 0.9 * g:
                        cands.append((abs(sx - edge), k))
        h["stem_cands"] = [k for _, k in sorted(cands)]
    # Doppeldruck: zweiter Kopf am selben Ort bekommt den naechsten Hals
    seen = defaultdict(list)
    for h in hg:
        seen[(round(h["x"], 1), round(h["y"], 1))].append(h)
    for hs in seen.values():
        used = set()
        for h in hs:
            pick = next((k for k in h["stem_cands"] if k not in used), h["stem_cands"][0] if h["stem_cands"] else None)
            h["stem"] = pick
            if pick is not None:
                used.add(pick)
    # Halsrichtung: Hals endet am untersten Kopf -> oben
    by_stem = defaultdict(list)
    for h in hg:
        if h["stem"] is not None:
            by_stem[h["stem"]].append(h)
    stem_info = {}
    for k, hs in by_stem.items():
        sx, y0, y1 = stems[k]
        g = hs[0]["g"]
        ymax = max(h["y"] for h in hs)
        ymin = min(h["y"] for h in hs)
        up = abs(y1 - ymax) < abs(y0 - ymin)
        far = y0 if up else y1
        # Balken
        nb = 0
        for (bx0, bx1, byl, byr) in beams:
            if bx0 - 0.3 * g <= sx <= bx1 + 0.3 * g:
                t = (sx - bx0) / max(1e-6, bx1 - bx0)
                by = byl + min(1.0, max(0.0, t)) * (byr - byl)
                if y0 - 0.35 * g <= by <= y1 + 0.35 * g and abs(by - far) < 3.2 * g:
                    nb += 1
        nf = 0
        for fx, fy, fname, fsz in V["flags"]:
            if fname in ("flags.ugrace", "flags.dgrace"):
                continue
            if abs(fx - sx) < 0.8 * g and abs(fy - far) < 0.8 * g:
                nf = max(nf, int(fname[-1]) - 2)
        stem_info[k] = dict(up=up, beams=nb, flags=nf, far=far, x=sx)
    # Ereignisse je Staff: Akkorde (gleicher Hals oder gleiche Spalte), Pausen
    events = []
    chord_id = 0
    evt_of_head = {}
    chords = defaultdict(list)
    for hi, h in enumerate(hg):
        key = ("s", h["stem"]) if h["stem"] is not None else ("n", h["staff"], round(h["cx"] / (0.9 * h["g"])))
        chords[key].append(hi)
    stray = [hi for hi, h in enumerate(hg) if h["stem"] is None]
    for key, idxs in chords.items():
        hs = [hg[i] for i in idxs]
        h0 = hs[0]
        g = h0["g"]
        grace = h0["size"] < 0.85 * g
        stem_k = h0["stem"]
        name = h0["name"][-2:]
        # Punkte
        ndots = 0
        for h in hs:
            row = []
            for dx_, dy_ in V["dots"]:
                if h["x"] + 1.1 * h["size"] <= dx_ <= h["x"] + 3.4 * h["size"] and \
                        (abs(dy_ - h["y"]) < .3 * g or abs(dy_ - (h["y"] - .5 * g)) < .3 * g):
                    row.append(dx_)
            ndots = max(ndots, _count_row(row, g))
        info = stem_info.get(stem_k)
        conf = 0.97
        base = None
        flags = 0
        stem = None
        reason = None
        if stem_k is not None:
            stem = "up" if info["up"] else "down"
            flags = max(info["beams"], info["flags"])
            if info["beams"] and info["flags"]:
                conf = 0.7
            if name == "s2":
                base = 4
            elif name == "s1":
                base = 8
                flags = 0
            else:
                base = None  # ganze Note mit Hals: Notensatz unklar
                conf = 0.3
        else:
            if name == "s0":
                base = 16
            else:
                base = None
                conf = 0.3
                reason = "Hals fehlt"
        dur = _dur(base, flags, ndots) if base is not None else None
        if base is not None and name == "s2" and flags > 3:
            dur = None
            conf = 0.3
        e = dict(kind="head", staff=h0["staff"], x=min(h["cx"] for h in hs) - 0.65 * g * 0, dur=dur, dots=ndots,
                 flags=flags, stem=stem, chord=chord_id, conf=conf, grace=grace, heads=idxs, reason=reason,
                 g=g, name=name)
        e["x"] = float(np.mean([h["x"] for h in hs]))
        events.append(e)
        for i in idxs:
            evt_of_head[i] = e
        chord_id += 1
    # Pausen
    for r in V["rests"]:
        g = staffs[r["staff"]][1]
        c = staffs[r["staff"]][0]
        nm = r["name"]
        k = nm.split(".")[1]
        base = {"0": 16, "1": 8, "2": 4, "3": 2, "4": 1}.get(k.rstrip("o"))
        dots = 0
        row = [dx_ for dx_, dy_ in V["dots"] if r["x"] + 0.6 * g <= dx_ <= r["x"] + 3.0 * g and abs(dy_ - r["y"]) < 1.3 * g]
        dots = _count_row(row, g)
        dur = None if base is None else int(base * (2 - 0.5 ** dots))
        e = dict(kind="rest", staff=r["staff"], x=r["x"], y=r["y"], dur=dur, dots=dots, flags=0, stem=None,
                 chord=chord_id, conf=0.95, grace=False, heads=[], g=g, name=nm,
                 whole_rest=(k.rstrip("o") == "0"), reason=None, rest_pos=(r["y"] - c) / g)
        chord_id += 1
        events.append(e)
    bars = {i: [b for b in V["bars"].get(i, [])] for i in range(n_st)}
    first_x = {i: staffs[i][2] for i in range(n_st)}
    # Taktart
    ts = timesig
    source = "parameter" if timesig else None
    if ts is None and V["timesig"]:
        ts, source = V["timesig"], "glyph"
    V["pitch"] = _vector_pitches(V, hg, staffs)
    return events, bars, first_x, ts, source, staffs, evt_of_head, V, hg


_ALTER = {"natural": 0, "flat": -1, "sharp": 1, "0": 0, "2": 1, "M2": -1, "flatflat": -2, "doublesharp": 2}


def _vector_pitches(V, hg, staffs):
    """Tonhoehe je Kopfglyph aus Schluessel, Vorzeichnung und Versetzungszeichen (gueltig bis Taktstrich,
    nur in derselben Oktave). Unabhaengige Gegenprobe zu vector_score.read_page; Rueckgabe {glyph_index: midi}."""
    out = {}
    for si, (c, g, left, _r) in enumerate(staffs):
        items = [("h", q["x"], gi, q) for gi, q in enumerate(hg) if q["staff"] == si]
        items += [("a", x, name, y) for x, y, name, s_ in V["acc"] if s_ == si]
        items += [("c", x, name, y) for x, y, name, s_ in V["clefs"] if s_ == si]
        items.sort(key=lambda t: t[1])
        bars = V["bars"].get(si, [])
        clef, key, changes, bar_i, prefix = None, {}, {}, 0, True
        for kind, x, ref, extra in items:
            while bar_i < len(bars) and x > bars[bar_i]:
                bar_i += 1
                changes.clear()
                prefix = False
            if kind == "c":
                clef = {"G": 34, "F": 22}.get(ref.split(".")[1][0])
                continue
            if clef is None:
                continue
            if kind == "a":
                step = clef + round(2 * (c - extra) / g)
                alt = _ALTER.get(ref.split(".")[1])
                if alt is None:
                    continue
                if prefix and x - left < g * (4.7 + 1.2 * len(key)) and alt:
                    key[step % 7] = alt
                else:
                    changes[step] = alt
                continue
            prefix = False
            q = extra
            step = clef + round(2 * (c - q["y"]) / g)
            alt = changes.get(step, key.get(step % 7, 0))
            out[ref] = 12 * (step // 7 + 1) + (0, 2, 4, 5, 7, 9, 11)[step % 7] + alt
    return out


def _count_row(xs, g):
    """Zahl der Punkte in einer Reihe (Abstand ~0.9 g)."""
    xs = sorted(xs)
    n = 0
    last = None
    for x in xs:
        if last is None or x - last > 0.4 * g:
            n += 1
            last = x
    return min(n, 3)


# ---------------------------------------------------------------- Rasterweg

_LAST = None
NORM = 12  # Pixel je Notenlinienabstand im Arbeitsbild


def _workimage(gray, gap, staves=None):
    import cv2 as cv
    s = NORM / gap
    img = cv.resize(gray, (max(1, round(gray.shape[1] * s)), max(1, round(gray.shape[0] * s))),
                    interpolation=cv.INTER_AREA if s < 1 else cv.INTER_LINEAR)
    ink = cv.adaptiveThreshold(img, 255, cv.ADAPTIVE_THRESH_GAUSSIAN_C, cv.THRESH_BINARY_INV, 33, 22)
    ink = (ink > 0).astype(np.uint8)
    # duenne waagerechte Striche (Notenlinien, Hilfslinien) entfernen, dicke Teile bleiben
    hor = cv.morphologyEx(ink, cv.MORPH_OPEN, np.ones((1, 9), np.uint8))
    thick = cv.morphologyEx(ink, cv.MORPH_OPEN, np.ones((4, 1), np.uint8))
    clean = ink & ~(hor & ~thick)
    return s, ink, clean, thick & clean


def _runs(col, lo, hi):
    """Zusammenhaengende Einsen in col[lo:hi] als (start, ende) mit ende exklusiv."""
    seg = col[lo:hi].astype(np.int8)
    d = np.diff(np.r_[0, seg, 0])
    st = np.flatnonzero(d == 1) + lo
    en = np.flatnonzero(d == -1) + lo
    return list(zip(st, en))


def _find_stem(vert, cx, cy, side_hint=None):
    """Sucht senkrechten Strich nahe dem Kopfrand. Liefert (x, r0, r1, seite) oder None."""
    best = None
    h, w = vert.shape
    for side, off in (("right", 6.5), ("left", -6.5)):
        for dx in range(-3, 4):
            x = int(round(cx + off + dx))
            if not 0 <= x < w:
                continue
            for r0, r1 in _runs(vert[:, x], max(0, int(cy) - 60), min(h, int(cy) + 61)):
                if r0 - 7 <= cy <= r1 + 7 and r1 - r0 >= 24:
                    score = (r1 - r0) - 2 * abs(dx)
                    if best is None or score > best[0]:
                        best = (score, x, r0, r1, side)
    return None if best is None else best[1:]


def _small_blobs(img, pst=None):
    """Schwerpunkte kleiner runder Flecken (Punkte) im bereinigten Bild. Echte Punkte liegen in Zwischenraeumen
    (Linienmitte + 0,5 g), nie auf einer Notenlinie."""
    import cv2 as cv
    n, lab, st, cents = cv.connectedComponentsWithStats(img, connectivity=8)
    out = []
    for i in range(1, n):
        w, h, area = st[i, 2], st[i, 3], st[i, 4]
        if 2 <= w <= 7 and 2 <= h <= 7 and 5 <= area <= 36 and area >= 0.45 * w * h:
            bx, by = float(cents[i][0]), float(cents[i][1])
            if pst:
                c, g = min(pst, key=lambda q: abs(by - q[0]))
                off = ((by - c) / g + 0.5) % 1.0   # 0 = Mitte eines Zwischenraums
                off = min(off, 1.0 - off) * g
                if off > 2.6 and abs(by - c) < 3.5 * g:
                    continue
            out.append((bx, by))
    return out


def _blob_dots(blobs, x0, x1, ys, tol=2.6):
    """x-Positionen der Punkte in x0..x1, deren y nahe einer der Zeilen ys liegt."""
    return sorted(bx for bx, by in blobs if x0 <= bx <= x1 and any(abs(by - y) <= tol for y in ys))


def _annotate_raster(gray, heads, staves, timesig):
    import cv2 as cv
    gaps = [g for _c, g in staves]
    gap = float(np.median(gaps)) if gaps else 12.0
    s, ink, clean, thick = _workimage(gray, gap, staves)
    vert = cv.morphologyEx(cv.morphologyEx(clean, cv.MORPH_CLOSE, np.ones((5, 1), np.uint8)), cv.MORPH_OPEN,
                           np.ones((int(NORM * 2.0), 1), np.uint8))
    vert = cv.dilate(vert, np.ones((1, 1), np.uint8))
    pst = [(c * s, g * s) for c, g in staves]
    H, W = ink.shape
    hs = []
    for i, h in enumerate(heads):
        hs.append(dict(i=i, cx=h["x"] * s, cy=h["y"] * s, staff=int(h["staff"]), cls=h.get("head"),
                       hconf=float(h.get("confidence", 1.0))))
    # Koepfe aus dem Bild loeschen (fuer Zeichen-Zerlegung)
    nohead = clean.copy()
    for h in hs:
        cv.ellipse(nohead, (int(round(h["cx"])), int(round(h["cy"]))), (9, 7), 0, 0, 360, 0, -1)
    blobs = _small_blobs(nohead, pst)
    # Hals je Kopf
    for h in hs:
        st = _find_stem(vert, h["cx"], h["cy"])
        h["stem"] = st
    # Staemme zusammenfassen
    stems = []
    for h in hs:
        if h["stem"] is None:
            continue
        x, r0, r1, side = h["stem"]
        for k, sm in enumerate(stems):
            overlap = min(sm["r1"], r1) - max(sm["r0"], r0)
            if abs(sm["x"] - x) <= 4 and overlap >= 20 and sm["staff"] == h["staff"]:
                sm["heads"].append(h)
                sm["r0"] = min(sm["r0"], r0)
                sm["r1"] = max(sm["r1"], r1)
                h["sid"] = k
                break
        else:
            h["sid"] = len(stems)
            stems.append(dict(x=x, r0=r0, r1=r1, staff=h["staff"], heads=[h]))
    # Koepfe ohne eigenen Hals (versetzte Koepfe eines Akkords): vorhandenen Hals in der Naehe nutzen
    for h in hs:
        if h["stem"] is not None:
            continue
        near = [(abs(sm["x"] - h["cx"]), k) for k, sm in enumerate(stems)
                if sm["staff"] == h["staff"] and abs(sm["x"] - h["cx"]) <= 13 and sm["r0"] - 42 <= h["cy"] <= sm["r1"] + 42]
        if near:
            k = min(near)[1]
            h["sid"] = k
            h["stem"] = (stems[k]["x"], stems[k]["r0"], stems[k]["r1"], "near")
            stems[k]["heads"].append(h)
    for sm in stems:
        ys = [q["cy"] for q in sm["heads"]]
        up = abs(sm["r1"] - max(ys)) < abs(sm["r0"] - min(ys))
        sm["up"] = up
        xi = int(round(sm["x"]))
        if up:
            y = int(sm["r0"])
            while y > 1 and clean[max(0, y - 3):y, max(0, xi - 1):xi + 2].any():
                y -= 1
            sm["r0"] = y
            sm["tip"] = y
        else:
            y = int(sm["r1"])
            while y < clean.shape[0] - 3 and clean[y + 1:y + 4, max(0, xi - 1):xi + 2].any():
                y += 1
            sm["r1"] = y
            sm["tip"] = y
    # Balken und Faehnchen
    thickc = thick
    def ink_at(x, y, r=1):
        x = int(round(x)); y = int(round(y))
        if not (0 <= x < W and 0 <= y < H):
            return False
        return bool(thickc[max(0, y - r):y + r + 1, x].any())

    def seg_cover(xa, ya, xb, yb):
        n = max(2, int(abs(xb - xa)))
        hit = 0
        for t in range(n + 1):
            x = xa + (xb - xa) * t / n
            y = ya + (yb - ya) * t / n
            hit += ink_at(x, y, 1)
        return hit / (n + 1)

    order = sorted(range(len(stems)), key=lambda k: (stems[k]["staff"], stems[k]["x"]))
    for k in range(len(stems)):
        stems[k]["lv"] = 0
        stems[k]["linked"] = False
    for ai, bi in zip(order, order[1:]):
        a, b = stems[ai], stems[bi]
        if a["staff"] != b["staff"] or a["up"] != b["up"]:
            continue
        dx = b["x"] - a["x"]
        if not 1.2 * NORM <= dx <= 12 * NORM:
            continue
        sign = 1 if a["up"] else -1
        lv = 0
        for k in range(4):
            off = sign * (3 + 9 * k)
            if seg_cover(a["x"] + 3, a["tip"] + off, b["x"] - 3, b["tip"] + off) >= 0.85:
                lv += 1
            else:
                break
        if lv:
            a["linked"] = b["linked"] = True
            a["lv"] = max(a["lv"], lv)
            b["lv"] = max(b["lv"], lv)
    for k, sm in enumerate(stems):
        # Teilbalken (Stummel) und Faehnchen
        sign = 1 if sm["up"] else -1
        if sm["linked"]:
            lv = sm["lv"]
            while lv < 4:
                off = sign * (3 + 9 * lv)
                stub_r = seg_cover(sm["x"] + 3, sm["tip"] + off, sm["x"] + 11, sm["tip"] + off)
                stub_l = seg_cover(sm["x"] - 11, sm["tip"] + off, sm["x"] - 3, sm["tip"] + off)
                if max(stub_r, stub_l) >= 0.9 and False:
                    lv += 1
                else:
                    break
            sm["beams"], sm["flags"] = sm["lv"], 0
        else:
            sm["beams"] = 0
            sm["flags"] = _count_flags(clean, sm, pst)
    global _LAST
    _LAST = dict(stems=stems, hs=hs, s=s, clean=clean, thick=thick, blobs=blobs)
    return _raster_events_finish(gray, hs, stems, pst, s, clean, nohead, vert, ink, timesig, staves, blobs)


def _on_line(run, pst, sm):
    """Kurzer Lauf genau auf einer Notenlinie: Linienrest, kein Faehnchen."""
    if not pst:
        return False
    c, g = pst[sm["staff"]]
    mid = (run[0] + run[1]) / 2.0
    rel = (mid - c) / g
    return abs(rel - round(rel)) * g <= 1.5 and (run[1] - run[0]) <= 5 and abs(round(rel)) <= 2


def _count_flags(clean, sm, pst=None):
    """Zaehlt Faehnchen rechts vom Hals am Halsende als Baender in schmalem Streifen."""
    x = int(sm["x"])
    sign = 1 if sm["up"] else -1
    tip = int(sm["tip"])
    H, W = clean.shape
    ys = [q["cy"] for q in sm["heads"]]
    room = (sm["r1"] - (max(ys) + 8)) if not sm["up"] else ((min(ys) - 8) - sm["r0"])
    span = max(0, min(40, int(room)))  # nicht in den Kopf hineinzaehlen
    lo, hi = (tip - 2, tip + span) if sign == 1 else (tip - span, tip + 3)
    lo, hi = max(0, lo), min(H, hi)
    counts = []
    for dx in (4, 6, 8, 10):
        if x + dx < W:
            counts.append(len([r for r in _runs(clean[:, x + dx], lo, hi) if r[1] - r[0] >= 2 and not _on_line(r, pst, sm)]))
    if not counts:
        return 0
    counts.sort()
    return min(counts[len(counts) // 2], 3)


def _raster_events_finish(gray, hs, stems, pst, s, clean, nohead, vert, ink, timesig, staves, blobs):
    import cv2 as cv
    H, W = ink.shape
    n_st = len(pst)
    # Akkorde: gemeinsame Staemme, sonst Spalten ohne Hals (Ganze)
    chords = []
    by_sid = defaultdict(list)
    loose = []
    for h in hs:
        if h.get("sid") is not None and h["stem"] is not None:
            by_sid[h["sid"]].append(h)
        else:
            loose.append(h)
    groups = [(("s", sid), hh) for sid, hh in by_sid.items()]
    loose.sort(key=lambda h: (h["staff"], h["cx"]))
    cur = []
    for h in loose:
        if cur and cur[-1]["staff"] == h["staff"] and h["cx"] - cur[-1]["cx"] < 15:
            cur.append(h)
        else:
            if cur:
                groups.append((("n", len(groups)), cur))
            cur = [h]
    if cur:
        groups.append((("n", len(groups)), cur))
    events = []
    evt_of_head = {}
    cid = 0
    for key, hh in groups:
        g = pst[hh[0]["staff"]][1]
        sm = stems[key[1]] if key[0] == "s" else None
        # Fuellung
        fills = []
        for h in hh:
            x, y = int(round(h["cx"])), int(round(h["cy"]))
            box = clean[max(0, y - 2):y + 3, max(0, x - 2):x + 3]
            fills.append(float(box.mean()) if box.size else 0.0)
        fill = float(np.mean(fills))
        classes = [h["cls"] for h in hh if h["cls"]]
        if classes:
            # Kopfklasse des Kopferkenners (heads-v4) ist massgeblich; Fuellmessung nur zur Gegenprobe
            n_f = sum(1 for c in classes if c == "s2")
            filled = n_f * 2 > len(classes)
            hollow = not filled
            agree = (filled and fill >= 0.5) or (hollow and fill <= 0.55)
            conf = 0.93 if agree else 0.6
        else:
            filled = fill >= 0.6
            hollow = fill <= 0.35
            conf = 0.85
        base = None
        reason = None
        flags = 0
        whole_cls = bool(classes) and all(c == "s0" for c in classes)
        if sm is not None:
            stem = "up" if sm["up"] else "down"
            flags = max(sm["beams"], sm["flags"])
            if filled:
                base = 4
            elif hollow:
                base = 8
                flags = 0
                if sm["beams"] or sm["flags"]:
                    conf = min(conf, 0.5)
                if whole_cls:
                    conf = min(conf, 0.4)
            else:
                base = None
                conf = 0.3
                reason = "Kopf weder deutlich hohl noch gefuellt"
            if sm["beams"] and sm["flags"]:
                conf = min(conf, 0.7)
        else:
            stem = None
            if whole_cls:
                base = 16
            elif hollow and not classes and fill <= 0.35:
                base = 16
                conf = 0.6
            else:
                base = None
                conf = 0.3
                reason = "Hals fehlt"
        # Punkte
        ndots = 0
        for h in hh:
            cx, cy = h["cx"], h["cy"]
            row = _blob_dots(blobs, cx + 12, cx + 9 + 2.4 * NORM, [cy, cy - 6])
            # nur Punkte zaehlen, die nicht auf dem Hals liegen
            if sm is not None:
                row = [x for x in row if abs(x - sm["x"]) > 3]
            ndots = max(ndots, _count_row(row, NORM))
        dur = _dur(base, flags, ndots) if base is not None else None
        if base == 4 and flags > 3:
            dur = None
            conf = 0.3
        if dur is None and reason is None and base is not None:
            reason = "Dauer nicht in Sechzehnteln darstellbar"
            conf = min(conf, 0.4)
        x = float(np.mean([h["cx"] for h in hh]))
        e = dict(kind="head", staff=hh[0]["staff"], x=x, dur=dur, dots=ndots, flags=flags, stem=stem, chord=cid,
                 conf=conf, grace=False, heads=[h["i"] for h in hh], reason=reason, g=g, name="s?")
        events.append(e)
        for h in hh:
            evt_of_head[h["i"]] = e
        cid += 1
    # Taktstriche und Systemanfang
    bars_by_staff, first_x = _raster_bars(ink, vert, pst, hs, s)
    # Pausen
    rests = _raster_rests(clean, nohead, vert, pst, hs, stems, bars_by_staff, blobs)
    for r in rests:
        r["chord"] = cid
        cid += 1
        events.append(r)
    # Koordinaten zurueck auf Seitenpixel
    inv = 1.0 / s
    for e in events:
        e["x"] = e["x"] * inv
        if "y" in e:
            e["y"] = e["y"] * inv
    bars_px = {i: [b * inv for b in v] for i, v in bars_by_staff.items()}
    first_px = {i: v * inv for i, v in first_x.items()}
    pstaves = [(c * inv, g * inv) for c, g in pst]
    ts = timesig
    return events, bars_px, first_px, ts, ("parameter" if timesig else None), pstaves, evt_of_head


def _raster_bars(ink, vert, pst, hs, s):
    H, W = ink.shape
    bars = {}
    first = {}
    raw = {}
    for i, (c, g) in enumerate(pst):
        y0, y1 = int(round(c - 2 * g)) + 2, int(round(c + 2 * g)) - 1
        y0, y1 = max(0, y0), min(H, y1)
        frac = (ink[y0:y1].mean(axis=0) if y1 > y0 else np.zeros(W))
        cols = np.flatnonzero(frac > 0.93)
        groups = np.split(cols, np.where(np.diff(cols) > 1)[0] + 1) if cols.size else []
        raw[i] = [float(g_.mean()) for g_ in groups if g_.size and g_.size <= 5]
        # linker Rand der Linien
        row = ink[int(round(c))] if 0 <= int(round(c)) < H else np.zeros(W)
        xs = np.flatnonzero(row)
        first[i] = float(xs[0]) if xs.size else 0.0
    # nur Striche ohne Kopf in der Naehe
    for i in raw:
        mine = [h for h in hs if h["staff"] == i]
        out = []
        for b in raw[i]:
            if any(abs(h["cx"] - b) < 10 for h in mine):
                continue
            if b - first[i] < 2.0 * pst[i][1]:
                continue
            out.append(b)
        bars[i] = out
    # Paar-Vereinigung: Taktstrich eines Systems gilt fuer das Paar
    for p in range(0, len(pst) - 1, 2):
        u = sorted(bars[p] + bars[p + 1])
        merged = []
        for b in u:
            if merged and b - merged[-1] < 1.2 * NORM:
                continue
            merged.append(b)
        bars[p] = bars[p + 1] = merged
    # Doppelstriche zusammenfassen
    for i in bars:
        m = []
        for b in bars[i]:
            if m and b - m[-1] < 1.2 * pst[i][1]:
                continue
            m.append(b)
        bars[i] = m
    return bars, first


def _raster_rests(clean, nohead, vert, pst, hs, stems, bars, blobs):
    """Pausen als freistehende Komponenten im System (Geometrie in Linienabstaenden), ohne Vorlagen.

    Messwerte aus Emmentaler-Pausen bei 12 Pixel je Linienabstand (g): Ganz/Halbe w=1,5 g, h=0,6 g, gefuellt;
    Viertel w=1,0-1,1 g, h=2,9 g; Achtel w=1,0-1,1 g, h=1,9-2,0 g; Sechzehntel w=1,3 g, h=2,9 g."""
    import cv2 as cv
    H, W = clean.shape
    work = cv.morphologyEx(nohead, cv.MORPH_CLOSE, np.ones((5, 3), np.uint8))
    stemmask = np.zeros(work.shape, np.uint8)
    for sm in stems:
        x = int(sm["x"])
        stemmask[max(0, int(sm["r0"]) - 2):int(sm["r1"]) + 3, max(0, x - 2):x + 3] = 1
    n, lab, st, cent = cv.connectedComponentsWithStats(work, connectivity=8)
    attached = set(np.unique(lab[stemmask > 0]).tolist())
    # Systemvorspann (Schluessel, Vorzeichnung, Taktart) je System: Kette aus dem Schluessel nach rechts
    prefix_end = {}
    for si, (c, g) in enumerate(pst):
        comps = []
        for i in range(1, n):
            x, y, w, h, area = [int(v) for v in st[i]]
            if abs(y + h / 2.0 - c) <= 3.2 * g and area >= 4:
                comps.append((x, x + w, h, w))
        comps.sort()
        clef = next((q for q in comps if q[2] >= 3.8 * g and q[3] >= 1.3 * g and q[3] <= 3.5 * g), None)
        if clef is None:
            prefix_end[si] = 0
            continue
        end = clef[1]
        for q in comps:
            if q[0] > end + 1.7 * g:
                break
            if q[1] > end and q[0] >= clef[0]:
                end = q[1]
        prefix_end[si] = end
    cands = []
    for i in range(1, n):
        if i in attached:
            continue
        x, y, w, h, area = [int(v) for v in st[i]]
        cx, cy = x + w / 2.0, y + h / 2.0
        si = min(range(len(pst)), key=lambda j: abs(cy - pst[j][0]))
        c, g = pst[si]
        if abs(cy - c) > 3.8 * g:
            continue
        if x < prefix_end.get(si, 0):
            continue
        gw, gh = w / g, h / g
        fillr = area / float(max(1, w * h))
        rel_top, rel_bot = (y - c) / g, (y + h - c) / g
        kind = None
        conf = 0.55
        if 1.3 <= gw <= 1.8 and 0.45 <= gh <= 0.85 and fillr >= 0.8:
            if abs(rel_bot) <= 0.3 and rel_top > -0.9:
                kind, conf = "1", 0.8
            elif abs(rel_top + 0.95) <= 0.3:
                kind, conf = "0", 0.8
        elif 0.85 <= gw <= 1.2 and 2.5 <= gh <= 3.25 and 0.28 <= fillr <= 0.6:
            kind = "2"
        elif 1.2 < gw <= 1.55 and 2.5 <= gh <= 3.25 and 0.25 <= fillr <= 0.6:
            kind = "4"
        elif 0.85 <= gw <= 1.25 and 1.6 <= gh <= 2.4 and 0.26 <= fillr <= 0.6:
            kind = "3"
        if kind:
            cands.append(dict(x=x, y=y, w=w, h=h, cy=cy, cx=cx, si=si, kind=kind, conf=conf, c=c, g=g))
    # Ziffern der Taktart (zwei uebereinander) ausschliessen
    drop = set()
    for a in cands:
        for b in cands:
            if a is not b and a["si"] == b["si"] and abs(a["cx"] - b["cx"]) < 0.8 * a["g"] and \
                    0.8 * a["g"] < abs(a["cy"] - b["cy"]) < 2.4 * a["g"] and a["kind"] in ("3", "2") \
                    and b["kind"] in ("3", "2") and a["cy"] < a["c"] < b["cy"] + a["g"]:
                drop.update((id(a), id(b)))
    rests = []
    for a in cands:
        if id(a) in drop:
            continue
        # Versetzungszeichen: Kopf unmittelbar rechts daneben
        near = [q for q in hs if q["staff"] == a["si"] and 0.1 * a["g"] < q["cx"] - (a["x"] + a["w"]) < 1.7 * a["g"]
                and abs(q["cy"] - a["cy"]) < 1.8 * a["g"]]
        if near and a["kind"] in ("2", "3", "4"):
            continue
        rests.append(dict(kind="rest", staff=a["si"], x=float(a["x"]), y=float(a["cy"]), dur=None, dots=0, flags=0,
                          stem=None, conf=a["conf"], grace=False, heads=[], g=a["g"], name="rests." + a["kind"],
                          whole_rest=(a["kind"] == "0"), reason=None, rest_pos=(a["cy"] - a["c"]) / a["g"],
                          bbox=(a["x"], a["y"], a["w"], a["h"])))
    for r in rests:
        k = r["name"].split(".")[1]
        base = {"0": 16, "1": 8, "2": 4, "3": 2, "4": 1}[k]
        x, y, w, h = r["bbox"]
        row = _blob_dots(blobs, x + w + 1, x + w + 2.2 * NORM, [r["y"] - 3, r["y"], r["y"] + 3])
        nd = _count_row(row, NORM)
        r["dots"] = nd
        r["dur"] = int(base * (2 - 0.5 ** nd))
    return rests


# ---------------------------------------------------------------- Vorzeichen, Tonart, Tonhoehe (Rasterweg)
# Herkunft: Loesung von Claude 2 (Commit 32995350, durations.py): Schluessel- und Vorzeichensuche mit
# Mittelwertbildern, Vorzeichnung am Zeilenanfang, Versetzungszeichen mit Gueltigkeit bis zum Taktstrich,
# Aufloesung, daraus MIDI-Tonhoehe. Nur dieser Teil wurde uebernommen (Dauern kommen aus dem Rasterweg oben).
# Die Mittelwertbilder sind nur aus Entwicklungsstuecken (Emmentaler) gebildet; fremde Notenschriften
# werden schlechter gelesen.

PITCH_GAP = 12.0
_PC = (0, 2, 4, 5, 7, 9, 11)
_ALT = {"sharp": 1, "flat": -1, "natural": 0}
_PITCH_BOX = {"G": (-1, -56, 31, 34), "F": (-2, -14, 33, 32), "G_change": (-1, -39, 22, 24),
              "F_change": (-1, -10, 24, 24), "sharp": (-1, -16, 13, 16), "natural": (-1, -16, 9, 16),
              "flat": (-1, -22, 10, 9)}
_PITCH_BLOB = (
    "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"
)
_PITCH_TEMPLATES = None


def _pitch_templates():
    global _PITCH_TEMPLATES
    if _PITCH_TEMPLATES is None:
        import base64
        import io
        import zlib
        raw = np.load(io.BytesIO(zlib.decompress(base64.b64decode(_PITCH_BLOB))))
        _PITCH_TEMPLATES = {k.split("__", 1)[1]: raw[k] for k in raw.files if k.startswith("symbols__")}
    return _PITCH_TEMPLATES


def _pitch_ink(page_image, staves):
    """Tintenbild (bool) auf PITCH_GAP Pixel je Linienabstand, dazu Skalierung."""
    import cv2 as cv
    img = np.asarray(page_image)
    if img.ndim == 3:
        img = cv.cvtColor(img.astype("uint8"), cv.COLOR_BGR2GRAY)
    if img.dtype == bool:
        img = img.astype("uint8") * 255
    img = img.astype("uint8")
    if (img > 127).mean() > .5:
        img = cv.adaptiveThreshold(img, 255, cv.ADAPTIVE_THRESH_GAUSSIAN_C, cv.THRESH_BINARY_INV, 33, 22)
    gap = float(np.median([g for _, g in staves]))
    f = PITCH_GAP / gap
    if abs(f - 1) > .04:
        img = cv.resize(img, None, fx=f, fy=f, interpolation=cv.INTER_AREA)
    else:
        f = 1.0
    return img > 100, f


def _pitch_match(band, tpl, thr):
    import cv2 as cv
    corr = cv.matchTemplate(band, tpl, cv.TM_CCOEFF_NORMED)
    mx = cv.dilate(corr, np.ones((13, 9), "uint8"))
    ys, xs = np.where((corr > thr) & (mx == corr))
    return [(int(x), int(y), float(corr[y, x])) for x, y in zip(xs, ys)]


def _pitch_symbols(ink8, center, gap, tpls):
    """Schluessel und Vorzeichen eines Systems: (x, step, name, korrelation, breite), nach x sortiert."""
    top = max(0, int(round(center - 7 * gap)))
    band = ink8[top:int(round(center + 7 * gap))]
    found = []
    for name, tpl in tpls.items():
        if name not in _PITCH_BOX:
            continue
        l, t, _r, _d = _PITCH_BOX[name]
        thr = .67 if name[0] in "GF" else .70
        if band.shape[0] < tpl.shape[0] or band.shape[1] < tpl.shape[1]:
            continue
        for a, b, c in _pitch_match(band, tpl, thr):
            step = int(round((center - (top + b - t)) * 2 / gap))
            if name[0] in "GF":
                if step != (-2 if name.startswith("G") else 2):
                    continue
            elif abs(step) > 10:
                continue
            found.append((a - l, step, name, c, tpl.shape[1]))
    return sorted(found)


def _pitch_staff_extent(B, c, g):
    ok = np.zeros(B.shape[1], int)
    for k in range(-2, 3):
        y = int(round(c + k * g))
        ok += B[y - 1:y + 2].any(axis=0)
    cols = np.flatnonzero(ok >= 4)
    if not len(cols):
        return 0, B.shape[1] - 1
    return int(cols[0]), int(cols[-1])


def _staff_header(syms, left, g, first_note_x):
    """Schluessel, Vorzeichnung und Versetzungszeichen eines Systems aus den gefundenen Zeichen.

    Gibt dict(clef 'G'|'F'|None, clef_conf, key_raw [(x, step, name, korr, breite)], key_x, changes
    [(x, 'G'|'F')], accs [Versetzungszeichen]) zurueck. Die Vorzeichnung liegt hinter dem Schluessel,
    hoechstens (3,9 + 1,2 n) Linienabstaende weit und vor der ersten Note."""
    clefs = [s for s in syms if s[2][0] in "GF" and s[0] < left + 8 * g]
    first = max(clefs, key=lambda s: s[3], default=None)
    events = [s for s in syms if s[2][0] not in "GF"]
    out = dict(clef=None, clef_conf=.5, key_raw=[], accs=[], changes=[])
    clef_end = left
    if first:
        out["clef"] = "G" if first[2][0] == "G" else "F"
        out["clef_conf"] = float(first[3])
        clef_end = first[0] + first[4]
    n = 0
    for x, step, name, corr, wd in events:
        if first and name in _ALT and x > first[0] and x - first[0] < (3.9 + 1.2 * n) * g and x < first_note_x - g:
            out["key_raw"].append((x, step, name, corr, wd))
            n += 1
    key_end = max([clef_end] + [x + wd for x, _, _, _, wd in out["key_raw"]])
    key_x = {x for x, *_ in out["key_raw"]}
    out["accs"] = [e for e in events if e[2] in _ALT and e[0] not in key_x]
    out["changes"] = [(s[0], "G" if s[2][0] == "G" else "F") for s in syms
                      if s[2].endswith("_change") and first is not None and s[0] > first[0] + 2 * g and s[0] > key_end]
    return out


def _assign_pitches(hdr, members, bars, gap):
    """Tonhoehe je Kopf. members: Liste dicts x (Pixel im Tintenbild), step (Halbschritte ueber der Mittellinie),
    wd. bars: Taktstrich-x. Setzt in jedem dict pitch, alter, alter_source, accidental (oder None, wenn kein
    Schluessel erkannt). Versetzungszeichen gelten bis zum Taktstrich in genau der Notenlage, Aufloesung hebt auf."""
    clef = {"G": 34, "F": 22}.get(hdr["clef"])
    key = {}
    for x, step, name, corr, wd in hdr["key_raw"]:
        if clef is not None:
            key[(clef + step) % 7] = _ALT[name]
    used = set()
    for h in members:
        h["accidental"] = None
    for h in sorted(members, key=lambda h: h["x"]):
        best = None
        for k, (x, step, name, corr, wd) in enumerate(hdr["accs"]):
            if k in used:
                continue
            if .3 * gap <= h["x"] - (x + wd) <= 2.6 * gap and step == h["step"]:
                if best is None or h["x"] - (x + wd) < best[0]:
                    best = (h["x"] - (x + wd), k, name)
        if best:
            used.add(best[1])
            h["accidental"] = best[2]
    cur, changes = None, {}
    for h in sorted(members, key=lambda h: h["x"]):
        b = sum(1 for bx in bars if bx < h["x"] - 3)
        if b != cur:
            cur, changes = b, {}
        if clef is None:
            h.update(pitch=None, alter=None, alter_source=None)
            continue
        cl = clef
        for cx, cn in hdr["changes"]:
            if cx < h["x"] - 5:
                cl = {"G": 34, "F": 22}[cn]
        pos = cl + h["step"]
        if h["accidental"]:
            changes[pos] = _ALT[h["accidental"]]
        alter = changes.get(pos, key.get(pos % 7, 0))
        h["alter"] = alter
        h["alter_source"] = "Versetzung" if pos in changes else ("Vorzeichnung" if pos % 7 in key else "keine")
        h["pitch"] = 12 * (pos // 7 + 1) + _PC[pos % 7] + alter


def raster_pitches(page_image, heads, staves, bars=None):
    """Tonhoehe je Kopf aus Schluessel, Vorzeichnung und Versetzungszeichen im Bild (Rasterweg).

    heads: dicts x, y, staff (Seitenpixel); staves: [(center, gap)]; bars: {System: [Taktstrich-x in Seitenpixeln]}.
    Gibt je Kopf (gleiche Reihenfolge) dict(pitch, alter, alter_source, accidental) oder None zurueck, wenn der
    Schluessel des Systems nicht erkannt wurde. Verfahren von Claude 2 (Commit 32995350), siehe Abschnittskopf."""
    staves = _norm_staves(staves)
    out = [None] * len(heads)
    if not staves or not heads:
        return out
    B, f = _pitch_ink(page_image, staves)
    ink8 = B.astype("uint8") * 255
    tpls = _pitch_templates()
    for si, (c, g) in enumerate(staves):
        idx = [i for i, h in enumerate(heads) if int(h.get("staff", -1)) == si]
        if not idx:
            continue
        c, g = c * f, g * f
        members = []
        for i in idx:
            y = float(heads[i]["y"]) * f
            members.append(dict(i=i, x=float(heads[i]["x"]) * f, step=int(round((c - y) * 2 / g))))
        left, _right = _pitch_staff_extent(B, c, g)
        hdr = _staff_header(_pitch_symbols(ink8, c, g, tpls), left, g, min(m["x"] for m in members))
        _assign_pitches(hdr, members, [b * f for b in (bars or {}).get(si, [])], PITCH_GAP)
        for m in members:
            if m["pitch"] is not None:
                out[m["i"]] = dict(pitch=int(m["pitch"]), alter=m["alter"], alter_source=m["alter_source"],
                                   accidental=m["accidental"])
    return out


# ---------------------------------------------------------------- Einstieg

def annotate(page_image, heads=None, staves=None, page=None, scale=3.0, timesig=None, pickup_ok=False):
    """Siehe Moduldokumentation. Vektorweg wenn page gegeben, sonst Raster.

    Uebergangsregel: Wird (wie im alten pipeline.recognize) nur ein Score-dict uebergeben, kommt es
    unveraendert zurueck, bis pipeline.py die neue Signatur nutzt."""
    if heads is None and isinstance(page_image, dict):
        return page_image
    staves = _norm_staves(staves)
    if page is not None:
        return _run(heads, staves, scale, timesig, pickup_ok, vector=(page, scale))
    return _run(heads, staves, scale, timesig, pickup_ok, image=page_image)


def _run(heads, staves, scale, timesig, pickup_ok, vector=None, image=None):
    if not staves:
        notes = [dict(index=i, x=float(h["x"]), y=float(h["y"]), duration=None, dots=0, voice=1, confidence=0.0,
                      stem=None, chord=None, bar=None, grace=False, reason="keine Notensysteme erkannt", onset=None)
                 for i, h in enumerate(heads)]
        return dict(notes=notes, rests=[], measures=[], timesig=timesig, timesig_source="parameter" if timesig else None,
                    bars={})
    if vector is not None:
        page, sc = vector
        pt_staves = None
        V = None
        events, bars, first_x, ts, source, staffs, evt_of_head_g, V, hg = _annotate_vector(heads, staves, page, sc, timesig)
        k = sc
        evt_of_head = {}
        pitch_check = {}
        for i, h in enumerate(heads):
            hx, hy = h["x"] / k, h["y"] / k
            best = None
            for gi, q in enumerate(hg):
                d = abs(q["cx"] - hx) + abs(q["y"] - hy)
                if best is None or d < best[0]:
                    best = (d, gi)
            if best is not None and best[0] < 0.8 * V["staffs"][hg[best[1]]["staff"]][1]:
                evt_of_head[i] = evt_of_head_g.get(best[1])
                pitch_check[i] = V["pitch"].get(best[1])
        # Koordinaten der Ereignisse in Seitenpixel umrechnen
        for e in events:
            e["x"] *= k
            if "y" in e:
                e["y"] *= k
        bars_px = {i: [b * k for b in bs] for i, bs in bars.items()}
        first_px = {i: v * k for i, v in first_x.items()}
        pstaves = [(c * k, g * k) for c, g, _l, _r in staffs]
    else:
        from_raster = _annotate_raster(image, heads, staves, timesig)
        events, bars_px, first_px, ts, source, pstaves, evt_of_head = from_raster
    measures = _build_measures(events, bars_px, pstaves, ts, first_px)
    if ts is None:
        est = _estimate_timesig(measures)
        if est:
            ts, source = est, "geschaetzt"
            measures = _build_measures(events, bars_px, pstaves, ts, first_px)
    measures = _finish(events, measures, ts, source)
    _mark_partials(measures, pickup_ok)
    out = _pack(heads, events, measures, bars_px, ts, source, evt_of_head)
    if vector is not None:
        for i, n in enumerate(out["notes"]):
            n["pitch_check"] = pitch_check.get(i)
            given = heads[i].get("pitch")
            n["pitch_ok"] = None if n["pitch_check"] is None or given is None else bool(given == n["pitch_check"])
        out["accidentals"] = [dict(staff=si, x=float(x * vector[1]), name=nm.split(".")[1]) for x, y, nm, si in V["acc"]]
    else:
        _apply_raster_pitch(out, image, heads, staves)
    return out


def _apply_raster_pitch(out, image, heads, staves):
    """Rasterweg: Tonhoehe je Note aus Schluessel, Vorzeichnung und Versetzungszeichen (raster_pitches) setzen.
    Fehlt das Ergebnis (Fehler, kein Schluessel), bleibt es bei der Tonhoehe aus heads."""
    try:
        found = raster_pitches(image, heads, staves, out.get("bars"))
    except Exception:  # Zusatzpruefung darf die Dauererkennung nie abbrechen
        found = [None] * len(heads)
    for i, n in enumerate(out["notes"]):
        r = found[i]
        given = heads[i].get("pitch")
        n["pitch_given"] = given
        if r is None:
            n["pitch"], n["alter_source"] = given, None
            continue
        n.update(pitch=r["pitch"], alter=r["alter"], alter_source=r["alter_source"], accidental=r["accidental"])


def _pack(heads, events, measures, bars, ts, source, evt_of_head):
    notes = []
    for i, h in enumerate(heads):
        e = evt_of_head.get(i)
        if e is None:
            notes.append(dict(index=i, duration=None, dots=0, voice=1, confidence=0.0, stem=None,
                              chord=None, bar=None, grace=False, reason="nicht zugeordnet"))
            continue
        c = e["conf"]
        notes.append(dict(index=i, x=float(h["x"]), y=float(h["y"]), duration=None if e.get("grace") else e["dur"], dots=e["dots"],
                          voice=e["voice"] if e["voice"] in (1, 2) else 1, confidence=round(float(c), 3),
                          stem=e["stem"], chord=e["chord"], bar=e["bar"], grace=bool(e.get("grace")),
                          reason=e.get("reason"), staff=e["staff"]))
    rests = [dict(staff=e["staff"], x=float(e["x"]), y=float(e.get("y", 0.0)), duration=e["dur"], dots=e["dots"],
                  voice=e["voice"] if e["voice"] in (1, 2) else 1, confidence=round(float(e["conf"]), 3),
                  bar=e["bar"], kind=e["name"]) for e in events if e["kind"] == "rest"]
    ms = [dict(staff=m["staff"], bar=m["bar"], x0=m["x0"], x1=m["x1"], expected=m["expected"], sums=m["sums"],
               uncertain=m["uncertain"], reason="; ".join(m["reason"]), pickup=bool(m.get("pickup"))) for m in measures]
    return dict(notes=notes, rests=rests, measures=ms, timesig=ts, timesig_source=source, bars=bars)


# ---------------------------------------------------------------- Zeitachse

def timeline(result, staves=None, rests=None, measures=None, pickup_ok=False):
    """Onset und Dauer je Note, je Systempaar und Stimme, Sechzehntel = 1, fortlaufend ueber die Seite.

    result    Ergebnis von annotate() oder dessen Liste 'notes' (dann rests= und measures= mitgeben)
    staves    nur zur Paarbildung: System 2k ist die rechte, 2k+1 die linke Hand eines Paars
    Rueckgabe dict(notes=[dict(index, onset, duration, voice, uncertain)], rests=[dict(..., onset)],
                   measures=[dict(pair, bar, start, length, uncertain)], total=int|None)
    Ausserdem wird in result['notes'][i]['onset'] bzw. result['rests'][j]['onset'] gesetzt.

    Regeln
    - Takt k eines Paars beginnt bei der Summe der Taktlaengen davor (Systeme der Seite nacheinander).
      Taktlaenge = Taktart, bei Teiltakt (Auftakt/Wiederholung) seine Summe.
    - Onset je Stimme = Beginn des Takts + Summe der Dauern davor, Akkordtoene teilen den Einsatz.
    - Unsicherer Takt (Summe passt nicht, Dauer unklar, Taktart unbekannt, Triole/32tel): onset None fuer
      alle Noten dieses Systems in diesem Takt. Die Folgetakte werden mit nomineller Taktlaenge
      weitergezaehlt; ist die Taktlaenge unbekannt, bleibt ab dort onset None (kein stiller Standardwert).
    - Vorschlaege fuer Triolen: eine Dauer ist nur dann gueltig, wenn sie ganzzahlig ist; Triolen
      erzeugen Summenabweichungen und werden so als unsicherer Takt gemeldet (nicht erkannt als Triole).
    """
    if isinstance(result, dict):
        notes, rests = result["notes"], result["rests"] if rests is None else rests
        measures = result["measures"] if measures is None else measures
    else:
        notes, rests, measures = result, rests or [], measures or []
    by_pair = defaultdict(dict)
    for m in measures:
        by_pair[m["staff"] // 2].setdefault(m["bar"], []).append(m)
    start = {}
    mout = []
    t = 0
    nominal = None
    for m in measures:
        if m["expected"]:
            nominal = m["expected"]
    for pair in sorted(by_pair):
        bars = by_pair[pair]
        for b in range(max(bars) + 1):
            ms = bars.get(b, [])
            length = None
            for m in ms:
                if m.get("pickup") and m["sums"]:
                    length = max(m["sums"].values())
            if length is None:
                length = next((m["expected"] for m in ms if m["expected"]), nominal)
            start[(pair, b)] = t
            mout.append(dict(pair=pair, bar=b, start=t, length=length,
                             uncertain=any(m["uncertain"] for m in ms)))
            t = None if (t is None or length is None) else t + length
    unsure = {(m["staff"], m["bar"]): m["uncertain"] for m in measures}
    evs = defaultdict(dict)
    for n in notes:
        if n.get("bar") is None or n.get("grace"):
            continue
        key = (n["staff"], n["bar"], n["voice"])
        ev = evs[key].setdefault(("c", n["chord"]), dict(x=n["x"], dur=n["duration"], items=[]))
        ev["x"] = min(ev["x"], n["x"])
        ev["items"].append(n)
    for r in rests:
        evs[(r["staff"], r["bar"], r["voice"])][("r", id(r))] = dict(x=r["x"], dur=r["duration"], items=[r])
    for key, d in evs.items():
        si, bar, voice = key
        t0 = start.get((si // 2, bar))
        bad = t0 is None or unsure.get((si, bar), True)
        cur = t0
        for ev in sorted(d.values(), key=lambda e: e["x"]):
            on = None if (bad or cur is None or ev["dur"] is None) else cur
            for it in ev["items"]:
                it["onset"] = on
            cur = None if (bad or cur is None or ev["dur"] is None) else cur + ev["dur"]
    for n in notes:
        n.setdefault("onset", None)
    for r in rests:
        r.setdefault("onset", None)
    return dict(notes=[dict(index=n["index"], onset=n["onset"], duration=n["duration"], voice=n["voice"],
                            uncertain=n["onset"] is None or n["confidence"] < 0.9) for n in notes],
                rests=rests, measures=mout, total=t)
