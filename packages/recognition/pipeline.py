"""Erkennungs-Pipeline: Datei -> Score (packages/contracts/score.md), Fingersatz, Korrekturen.

Nutzt die Labor-Erkennung in lab/ (unveraendert, per sys.path eingebunden).
"""
import contextlib
import copy
import importlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEAD_MODEL = ROOT / ".local" / "corpus" / "heads-v4.npz"
SYMBOL_MODEL = ROOT / ".local" / "corpus" / "symbols.npz"
_PKG = Path(__file__).resolve().parent
for _p in (ROOT / "lab", ROOT / "packages" / "fingering-engine", _PKG):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


class RecognitionError(Exception):
    """Erkennung nicht moeglich (deutsche Meldung)."""


@contextlib.contextmanager
def _in_root():
    # Die Labor-Module lesen Modelle ueber relative Pfade.
    old = os.getcwd()
    os.chdir(ROOT)
    try:
        yield
    finally:
        os.chdir(old)


def _png(path, gray):
    import cv2 as cv
    ok, buf = cv.imencode(".png", gray)
    if not ok:
        raise RecognitionError("Seitenbild konnte nicht gespeichert werden.")
    Path(path).write_bytes(buf.tobytes())


def _require_models():
    missing = [p.name for p in (HEAD_MODEL, SYMBOL_MODEL) if not p.is_file()]
    if missing:
        raise RecognitionError(
            "Die Erkennungsmodelle fehlen (" + ", ".join(missing) + " in .local/corpus). "
            "Ohne sie koennen Fotos und Scans nicht gelesen werden.")


MAX_PAGE_WIDTH = 1800
NO_SHEET_WARNING = "Blatt nicht gefunden – Foto wird unverändert gezeigt"


def _paper_white(gray):
    """Ruhige Helligkeit: Papier auf weiss normalisieren (Beleuchtungsverlauf), keine Binarisierung."""
    import cv2 as cv
    import numpy as np
    h, w = gray.shape
    small = cv.resize(gray, (max(1, w // 4), max(1, h // 4)), interpolation=cv.INTER_AREA)
    bg = cv.medianBlur(cv.dilate(small, np.ones((9, 9), np.uint8)), 21)
    bg = cv.GaussianBlur(cv.resize(bg, (w, h), interpolation=cv.INTER_LINEAR), (0, 0), 8)
    out = gray.astype(np.float32) * 248.0 / np.maximum(bg.astype(np.float32), 40.0)
    return np.clip(out, 0, 255).astype(np.uint8)


def _display_view(gray):
    """Entzerrtes Seitenbild und Matrix Quelle -> Anzeige; None wenn kein Blatt gefunden wird."""
    import cv2 as cv
    import numpy as np
    import page_image
    h, w = gray.shape[:2]
    with _in_root():
        try:
            flat, flatten_m = page_image.flatten(gray)
            staves, turn = page_image.find_staves(flat)
        except Exception:
            return None
    scale = min(1.0, MAX_PAGE_WIDTH / w)
    matrix = np.diag([scale, scale, 1.0]) @ turn @ flatten_m
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    page = cv.warpPerspective(gray, matrix, size, flags=cv.INTER_AREA if scale < 1 else cv.INTER_LINEAR,
                              borderMode=cv.BORDER_CONSTANT, borderValue=255)
    bands = [(float(c * scale), float(g * scale)) for c, g in staves]
    return _paper_white(page), matrix, bands


def _to_display(notes, matrix):
    """Notenkoordinaten (und gap) mit der exakten Matrix ins Anzeigebild uebertragen."""
    import numpy as np
    for n in notes:
        gap = n.get("gap")
        a = matrix @ [n["x"], n["y"], 1.0]
        pt = a[:2] / a[2]
        if gap:
            b = matrix @ [n["x"], n["y"] + gap, 1.0]
            n["gap"] = float(np.hypot(*(b[:2] / b[2] - pt)))
        n["x"], n["y"] = float(pt[0]), float(pt[1])
    return notes


def _raster_page(gray):
    """Rastererkennung -> (notes, staves[(center, gap)], Hinweis, Seitenbild).

    Notenkoordinaten und Systeme beziehen sich auf das gelieferte Seitenbild: das entzerrte,
    zugeschnittene Blatt, bei nicht gefundenem Blatt das unveraenderte Original."""
    _require_models()
    with _in_root():
        import raster_pitch
        try:
            notes, num = raster_pitch.read_image(gray)
        except ValueError as exc:
            return [], [], str(exc), gray
    notes = sorted(notes, key=lambda n: (n["staff"], n["x"], n["y"]))
    view = _display_view(gray)
    if view is None:
        staves = []
        try:
            import numpy as np
            import page_image
            with _in_root():
                _, transform, st = page_image.normalize(gray)
            inv = np.linalg.inv(transform)
            nx = transform @ [gray.shape[1] / 2, 0, 1]
            nx = nx[0] / nx[2]
            for c, g in st:
                a = inv @ [nx, c, 1]
                b = inv @ [nx, c + g, 1]
                staves.append((float(a[1] / a[2]), float(abs(b[1] / b[2] - a[1] / a[2]))))
        except Exception:
            staves = []
        return notes, staves, NO_SHEET_WARNING, gray
    page, matrix, bands = view
    return _to_display(notes, matrix), bands, None, page


def _read_pages(path):
    """Liefert je Seite dict(gray, notes, staves, method, hint). Wird in Tests ersetzt."""
    import cv2 as cv
    import numpy as np
    path = Path(path)
    if not path.is_file():
        raise RecognitionError("Datei nicht gefunden.")
    if path.suffix.lower() == ".pdf":
        import pymupdf
        import vector_score
        try:
            doc = pymupdf.open(str(path))
        except Exception as exc:
            raise RecognitionError("PDF konnte nicht geoeffnet werden.") from exc
        with doc:
            for page in doc:
                pix = page.get_pixmap(matrix=pymupdf.Matrix(3, 3), colorspace=pymupdf.csGRAY)
                gray = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()
                try:
                    notes = vector_score.read_page(page)
                    staffs = vector_score.layout(page)[0]
                    for n in notes:
                        n.update(x=3 * n["x"], y=3 * n["y"], gap=3 * n["gap"])
                    yield dict(gray=gray, notes=notes, staves=[(3 * c, 3 * g) for c, g, *_ in staffs],
                               method="vector", hint=None)
                    continue
                except ValueError:
                    pass
                notes, staves, hint, page = _raster_page(gray)
                yield dict(gray=page, notes=notes, staves=staves, method="raster", hint=hint)
    else:
        gray = cv.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv.IMREAD_GRAYSCALE)
        if gray is None:
            raise RecognitionError("Das Bild ist nicht lesbar.")
        if gray.shape[1] > 2000:
            gray = cv.resize(gray, (1800, round(gray.shape[0] * 1800 / gray.shape[1])),
                             interpolation=cv.INTER_AREA)
        notes, staves, hint, page = _raster_page(gray)
        yield dict(gray=page, notes=notes, staves=staves, method="raster", hint=hint)


def _hand(index):
    return "R" if index % 2 == 0 else "L"


def _estimate_onsets(notes, staves):
    """Setzt onset je System aus der x-Reihenfolge; je Hand fortlaufend. True wenn geschaetzt."""
    counters = {"R": 0, "L": 0}
    by_staff = {}
    for n in notes:
        by_staff.setdefault(n["staff"], []).append(n)
    for si in sorted(by_staff):
        hand = _hand(si)
        gap = next((s["gap"] for s in staves if s["index"] == si), None) or 12.0
        tol = 0.6 * gap  # halbe Kopfbreite (Kopf ca. 1,2 Linienabstaende)
        group = None
        last_x = None
        for n in sorted(by_staff[si], key=lambda n: (n["x"], n["y"])):
            if group is None or n["x"] - last_x >= tol:
                group = counters[hand]
                counters[hand] += 1
            n["onset"] = group
            last_x = n["x"]
    return bool(notes)


def recognize(path, out_dir, score_id):
    path = Path(path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pages = []
    warnings = []
    estimated = False
    for idx, pg in enumerate(_read_pages(path)):
        gray = pg["gray"]
        _png(out_dir / f"{idx}.png", gray)
        h, w = gray.shape[:2]
        staves = []
        raw = pg["staves"]
        if raw:
            for i, (c, g) in enumerate(raw):
                staves.append(dict(index=i, top=round(c - 2 * g, 1), bottom=round(c + 2 * g, 1),
                                   hand=_hand(i), gap=g))
        else:
            # Ohne Liniensysteme: Systeme aus den Noten ableiten.
            for si in sorted({n["staff"] for n in pg["notes"]}):
                ys = [n["y"] for n in pg["notes"] if n["staff"] == si]
                g = next((n.get("gap") for n in pg["notes"] if n["staff"] == si and n.get("gap")), 12.0)
                staves.append(dict(index=si, top=round(min(ys) - g, 1), bottom=round(max(ys) + g, 1),
                                   hand=_hand(si), gap=g))
        if pg.get("hint"):
            warnings.append(f"Seite {idx + 1}: {pg['hint']}")
        if not pg["notes"]:
            warnings.append(f"Seite {idx + 1}: keine Noten erkannt.")
        elif len(staves) % 2:
            warnings.append(f"Seite {idx + 1}: ungerade Zahl von Systemen, Hände bitte prüfen.")
        notes = []
        for n in sorted(pg["notes"], key=lambda n: (n["staff"], n["x"], n["y"])):
            pitch = n.get("pitch")
            pitch = None if pitch is None else int(pitch)
            conf = float(n.get("confidence", 1.0))
            notes.append(dict(id=f"p{idx}n{len(notes)}", x=round(float(n["x"]), 1), y=round(float(n["y"]), 1),
                              staff=int(n["staff"]), pitch=pitch, onset=n.get("onset"),
                              duration=n.get("duration"), voice=1, confidence=round(conf, 3),
                              uncertain=bool(pitch is None or conf < 0.9)))
        if _estimate_onsets(notes, staves):
            estimated = True
        for s in staves:
            s.pop("gap", None)
        pages.append(dict(index=idx, image=f"/api/pages/{score_id}/{idx}.png", width=int(w), height=int(h),
                          method=pg["method"], staves=staves, notes=notes))
    if not pages:
        raise RecognitionError("Die Datei enthaelt keine Seiten.")
    score = dict(id=score_id, title=path.stem, pages=pages, warnings=warnings)
    try:
        durations = importlib.import_module("durations")
        result = durations.annotate(score)
        if isinstance(result, dict):
            score = result
        estimated = any(n.get("duration") is None for p in score["pages"] for n in p["notes"])
    except ImportError:
        pass
    except Exception as exc:  # fremdes Modul darf die Erkennung nicht abbrechen
        score["warnings"].append(f"Dauererkennung fehlgeschlagen ({type(exc).__name__}).")
    if estimated:
        score["warnings"].append("Notenlängen fehlen: Einsätze wurden aus der Reihenfolge geschätzt.")
    return score


def _engine():
    try:
        mod = importlib.import_module("timed")
        return mod.suggest_timed
    except (ImportError, AttributeError):
        return None


_REASONS = {"span": "Griff zu weit für dein Handprofil", "count": "Mehr als fünf Töne gleichzeitig"}


def fingering(score, profile, mode="all"):
    import fingering as engine
    out = {}
    hands = {"R": [], "L": []}
    for page in score["pages"]:
        hand_of = {s["index"]: s["hand"] for s in page["staves"]}
        for n in page["notes"]:
            if n.get("uncertain") or n.get("pitch") is None:
                out[n["id"]] = dict(finger=None, issue=None, reason="Erkennung unsicher")
                continue
            out[n["id"]] = dict(finger=None, issue=None, reason=None)
            hand = hand_of.get(n["staff"], _hand(n["staff"]))
            hands[hand].append((page["index"], n))
    timed = _engine()
    for hand, items in hands.items():
        if not items:
            continue
        items.sort(key=lambda t: (t[0], t[1]["staff"],
                                  t[1]["onset"] if t[1].get("onset") is not None else -1, t[1]["x"]))
        events = []  # je Anschlag: dict pitch -> [note ids]
        last = None
        for page_i, n in items:
            key = (page_i, n["staff"], n["onset"]) if n.get("onset") is not None else None
            if key is not None and key == last:
                events[-1].setdefault(n["pitch"], []).append(n["id"])
            else:
                events.append({n["pitch"]: [n["id"]]})
            last = key
        prof = profile[hand]
        pitches = [sorted(e) for e in events]
        args = (pitches, hand, int(prof["max"]), int(prof["comfortable"]), mode)
        if timed is not None:
            try:
                res = timed(*args)
            except TypeError:
                res = engine.suggest(*args)
        else:
            res = engine.suggest(*args)
        for ev, ps, r in zip(events, pitches, res):
            issue = r.get("issue")
            fingers = r.get("fingers") or [None] * len(ps)
            for p, f in zip(ps, fingers):
                for nid in ev[p]:
                    out[nid] = dict(finger=f, issue=issue, reason=_REASONS.get(issue))
    return out


def apply_corrections(score, corrections):
    new = copy.deepcopy(score)
    for page in new["pages"]:
        kept = []
        for n in page["notes"]:
            c = (corrections or {}).get(n["id"])
            if c:
                if c.get("deleted"):
                    continue
                if "pitch" in c:
                    p = c["pitch"]
                    if isinstance(p, bool) or not isinstance(p, int) or not 0 <= p <= 127:
                        raise ValueError("Tonhöhe muss eine ganze Zahl von 0 bis 127 sein")
                    n.update(pitch=p, confidence=1.0, uncertain=False)
            kept.append(n)
        page["notes"] = kept
    return new
