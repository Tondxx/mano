'''Fingersatz mit Zeit: suggest_timed(notes, hand, max_span, comfortable_span, mode).

notes: Liste von dicts mit onset (ganzzahlig oder None), duration (ganzzahlig >= 1
oder None = kein Halten), pitch (MIDI 0..127 oder None) und voice (beliebig).
Ergebnis: Liste gleicher Laenge und Reihenfolge, je Note
{'finger': 1..5 | None, 'issue': None | 'span' | 'count', 'reason': str | None}.

Verfahren: Noten mit gleichem Einsatz bilden einen Anschlag (Stimmen egal, gleiche
Tonhoehe zaehlt einmal). Ein Ton klingt von onset bis onset+duration. Per
dynamischer Programmierung ueber die Anschlaege wird die Fingerfolge mit den
geringsten Kosten gewaehlt. Zustand: Finger der gerade klingenden Toene. Ein noch
klingender Ton belegt seinen Finger, die laufende Stimme darf ihn nicht nehmen.
Kosten: Griffweite gegen Fingerabstand (nur gleichzeitig klingende Toene),
vertauschte Fingerreihenfolge, Bewegung zwischen zwei Anschlaegen wie in
fingering.py (Untersatz, Ueberschlag, Lagenwechsel), Umsetzen waehrend ein Ton
gehalten wird, Daumen oder kleiner Finger auf schwarzer Taste (nur Kosten).
Probleme: mehr als fuenf Toene gleichzeitig -> issue 'count'; klingende Toene
weiter auseinander als max_span -> issue 'span'. Betroffen sind die neu
angeschlagenen Noten, sie bekommen Finger None, nie ein stiller Ersatz. Die
Kette wird dort getrennt. Einsatz None: Finger None, reason 'Rhythmus unsicher',
die Kette bleibt bestehen. mode 'minimal' blendet nur aus (Einstieg, Untersatz,
Ueberschlag, Lagenwechsel, andere Tonzahl, Wechsel Halten/Nichthalten).

Grenzen: Keine Pausen-, Takt- oder Phrasenkenntnis, keine persoenliche
Fingerstaerke, Gewichte geschaetzt und nicht an Spielern geprueft. Kein
Versprechen anatomischer Spielbarkeit.
'''
import itertools

import fingering as _old

_BLACK = {1, 3, 6, 8, 10}
_REASONS = {
    'span': 'Griff zu weit für dein Handprofil',
    'count': 'Mehr als fünf Töne gleichzeitig',
}
_THUMB_HOME = {0, 5, 7}
_GAP = 4  # Pause in Zeiteinheiten, ab der Lagenwechsel billiger werden


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _check(notes, hand, max_span, comfortable_span, mode):
    if hand not in ('R', 'L'):
        raise ValueError('hand muss R oder L sein')
    if mode not in ('all', 'minimal'):
        raise ValueError('mode muss all oder minimal sein')
    if not _is_int(max_span) or not _is_int(comfortable_span):
        raise ValueError('Spannweiten muessen ganze Zahlen sein')
    if not 0 <= comfortable_span <= max_span <= 24:
        raise ValueError('0 <= comfortable_span <= max_span <= 24 verletzt')
    if not isinstance(notes, (list, tuple)):
        raise ValueError('notes muss eine Liste sein')
    for n in notes:
        if not isinstance(n, dict):
            raise TypeError('jede Note muss ein dict sein')
        p, o, d = n.get('pitch'), n.get('onset'), n.get('duration')
        if p is not None and (not _is_int(p) or not 0 <= p <= 127):
            raise ValueError('pitch: ganze Zahl 0..127 oder None')
        if o is not None and (not _is_int(o) or o < 0):
            raise ValueError('onset: ganze Zahl >= 0 oder None')
        if d is not None and (not _is_int(d) or d < 1):
            raise ValueError('duration: ganze Zahl >= 1 oder None')


def _events(notes):
    # -> sortierte Liste (onset, {pitch: end}) und Zuordnung Notenindex -> (onset, pitch)
    by = {}
    for i, n in enumerate(notes):
        if n.get('pitch') is None or n.get('onset') is None:
            continue
        o, p = n['onset'], n['pitch']
        end = o + (n['duration'] if n.get('duration') else 1)
        ev = by.setdefault(o, {})
        ev[p] = max(ev.get(p, 0), end)
    return sorted(by.items())


def _issues(evs, max_span):
    # Problem je Anschlag aus den klingenden Toenen (unabhaengig von Fingern).
    out = []
    held_flags = []
    sounding = {}  # pitch -> end
    for t, ev in evs:
        sounding = {p: e for p, e in sounding.items() if e > t}
        held_flags.append(any(p not in ev for p in sounding))
        sounding.update(ev)
        ps = sorted(sounding)
        if len(ps) > 5:
            out.append('count')
        elif ps[-1] - ps[0] > max_span:
            out.append('span')
        else:
            out.append(None)
    return out, held_flags


def _grip_cost(sound, new_pitches, hand, max_span, comf):
    # sound: nach Tonhoehe sortierte (pitch, finger). Nur Paare mit neuem Ton.
    cost = 0.0
    sign = 1 if hand == 'R' else -1
    for k in range(len(sound) - 1):
        (p1, f1), (p2, f2) = sound[k], sound[k + 1]
        if p1 not in new_pitches and p2 not in new_pitches:
            continue
        if (f2 - f1) * sign <= 0:
            cost += 8.0
            continue
        cost += _old._intra([p1, p2], (f1, f2), max_span, comf)
    return cost


def _candidates(free, n, hand):
    combos = list(itertools.combinations(free, n))
    if hand == 'L':
        combos = [tuple(reversed(c)) for c in combos]
    return combos


def _solve(evs, issues, hand, max_span, comf):
    # states: {(ref, held): (cost, backpointer)}; ref = ((pitch, finger), ...) des
    # letzten gefingerten Anschlags, held = ((pitch, finger, end), ...) klingend.
    start = ((), ())
    layers = []  # je Anschlag {state: (cost, prev_state)}
    cur = {start: (0.0, None)}
    for i, (t, ev) in enumerate(evs):
        nxt_t = evs[i + 1][0] if i + 1 < len(evs) else None
        new = {}
        for state, (c0, _) in cur.items():
            ref, held = state
            keep = tuple(h for h in held if h[2] > t and h[0] not in ev)
            if issues[i] is not None:
                st = ((), keep if nxt_t is None else tuple(h for h in keep if h[2] > nxt_t))
                if st not in new or c0 < new[st][0]:
                    new[st] = (c0, state)
                continue
            pitches = sorted(ev)
            used = {h[1] for h in keep}
            free = [f for f in range(1, 6) if f not in used]
            if len(free) < len(pitches):
                st = ((), tuple(h for h in keep if nxt_t is None or h[2] > nxt_t))
                if st not in new or c0 < new[st][0]:
                    new[st] = (c0, state)
                continue
            for combo in _candidates(free, len(pitches), hand):
                sound = sorted([(h[0], h[1]) for h in keep] + list(zip(pitches, combo)))
                cost = c0 + _grip_cost(sound, set(pitches), hand, max_span, comf)
                for p, f in zip(pitches, combo):
                    if f in (1, 5) and p % 12 in _BLACK:
                        cost += 0.8
                if ref:
                    d, kind = _old._step([x[0] for x in ref], [x[1] for x in ref],
                                         pitches, combo, hand, max_span, comf)
                    gap = t - max(x[2] for x in ref)
                    if gap >= _GAP:
                        d *= 0.5
                    cost += d
                    if kind in ('under', 'over') and any(
                            f == 1 and q % 12 in _THUMB_HOME for q, f in zip(pitches, combo)):
                        cost -= 0.4  # Tonleiterkonvention: Daumen bevorzugt auf C, F, G
                    if (hand == 'R' or kind == 'under') and kind in ('under', 'over') and min(
                            abs(q - x[0]) for q in pitches for x in ref) == 1:
                        cost -= 0.5  # Umsetzen am Halbton ist am bequemsten
                    if keep and kind == 'shift':
                        cost += 4.0
                newheld = keep + tuple((p, f, ev[p]) for p, f in zip(pitches, combo))
                if nxt_t is not None:
                    newheld = tuple(h for h in newheld if h[2] > nxt_t)
                st = (tuple((p, f, ev[p]) for p, f in zip(pitches, combo)), newheld)
                if st not in new or cost < new[st][0]:
                    new[st] = (cost, state)
        layers.append(new)
        cur = new
    if not layers:
        return []
    best = min(cur, key=lambda s: cur[s][0])
    path = [best]
    for i in range(len(layers) - 1, 0, -1):
        best = layers[i][best][1]
        path.append(best)
    path.reverse()
    return path


def suggest_timed(notes, hand, max_span, comfortable_span, mode='all'):
    _check(notes, hand, max_span, comfortable_span, mode)
    res = [dict(finger=None, issue=None, reason=None) for _ in notes]
    for i, n in enumerate(notes):
        if n.get('pitch') is None:
            res[i]['reason'] = 'Erkennung unsicher'
        elif n.get('onset') is None:
            res[i]['reason'] = 'Rhythmus unsicher'
    evs = _events(notes)
    if not evs:
        return res
    issues, heldflags = _issues(evs, max_span)
    path = _solve(evs, issues, hand, max_span, comfortable_span)
    shown = {}  # (onset, pitch) -> finger oder 'issue'
    prev = None  # (ref, hasheld) des letzten gefingerten Anschlags im Abschnitt
    for (t, ev), iss, state, hasheld in zip(evs, issues, path, heldflags):
        if iss is not None:
            for p in ev:
                shown[(t, p)] = iss
            prev = None
            continue
        ref, held = state
        fing = {x[0]: x[1] for x in ref}
        visible = True
        if mode == 'minimal' and prev is not None:
            pref, pheld = prev
            kind = _old._step([x[0] for x in pref], [x[1] for x in pref],
                              [x[0] for x in ref], [x[1] for x in ref],
                              hand, max_span, comfortable_span)[1]
            visible = (kind is not None or len(ref) != len(pref) or hasheld != pheld)
        for p, f in fing.items():
            shown[(t, p)] = f if visible else None
        prev = (ref, hasheld)
    for i, n in enumerate(notes):
        k = (n.get('onset'), n.get('pitch'))
        if k not in shown:
            continue
        v = shown[k]
        if v in ('span', 'count'):
            res[i] = dict(finger=None, issue=v, reason=_REASONS[v])
        else:
            res[i] = dict(finger=v, issue=None, reason=None)
    return res
