'''Fingersatzversuch (Prototyp): suggest(events, hand, max_span, comfortable_span, mode).

Verfahren: Fuer jeden Anschlag werden alle moeglichen Fingerkombinationen
erzeugt (rechts aufsteigend, links absteigend). Per dynamischer Programmierung
wird die Folge mit den geringsten Gesamtkosten gewaehlt. Kosten entstehen durch
Ueberschreiten der bequemen Weite (innerhalb eines Griffs und zwischen Toenen),
Richtung entgegen dem natuerlichen Lauf der Finger, Daumenuntersatz,
Ueberschlagen ueber den Daumen, gleichen Finger auf neuem Ton und
Lagenwechsel (Sprung, den die Hand nicht ohne Umsetzen erreicht).

Probleme ('count', 'span') haben immer Finger None und trennen die Eingabe in
unabhaengige Abschnitte; ueber ein Problem hinweg wird nichts geplant.
Modus 'minimal' blendet nur aus: gezeigt werden der Einstieg jedes Abschnitts
und Anschlaege mit Daumenuntersatz, Ueberschlag, Wechsel der Stimmenzahl oder Lagenwechsel. Die Wahl
selbst ist identisch zu 'all'.

Grenzen: Keine Tastenfarben (schwarz/weiss), keine Notenlaengen, keine
Haltetoene, keine Stimmfuehrung, keine persoenliche Fingerstaerke, nur eine
Hand. Zwischen zwei Griffen wird nur das naechstliegende Tonpaar verglichen.
Die Gewichte sind geschaetzt und nicht an echten Spielern geprueft. Kein
Versprechen anatomischer Spielbarkeit.
'''
import itertools


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _check(events, hand, max_span, comfortable_span, mode):
    if hand not in ('R', 'L'):
        raise ValueError('hand muss R oder L sein')
    if mode not in ('all', 'minimal'):
        raise ValueError('mode muss all oder minimal sein')
    if not _is_int(max_span) or not _is_int(comfortable_span):
        raise ValueError('Spannweiten muessen ganze Zahlen sein')
    if not 0 <= comfortable_span <= max_span <= 24:
        raise ValueError('0 <= comfortable_span <= max_span <= 24 verletzt')
    if not isinstance(events, (list, tuple)):
        raise ValueError('events muss eine Liste sein')
    for ev in events:
        if not isinstance(ev, (list, tuple)) or len(ev) == 0:
            raise ValueError('jeder Anschlag braucht mindestens einen Ton')
        prev = -1
        for n in ev:
            if not _is_int(n) or n < 0 or n > 127 or n <= prev:
                raise ValueError('Toene: ganze Zahlen 0..127, streng aufsteigend')
            prev = n


def _issue(ev, max_span):
    if len(ev) > 5:
        return 'count'
    if ev[-1] - ev[0] > max_span:
        return 'span'
    return None


def _candidates(n, hand):
    combos = list(itertools.combinations(range(1, 6), n))
    if hand == 'L':
        combos = [tuple(reversed(c)) for c in combos]
    return combos


def _intra(ev, fingers, max_span, comf):
    # Kosten eines gleichzeitigen Griffs: Weite je Tonpaar gegen Fingerabstand.
    cost = 0.0
    for k in range(len(ev) - 1):
        s = ev[k + 1] - ev[k]
        g = abs(fingers[k + 1] - fingers[k])
        cap = comf * g / 4.0
        reach = max_span * g / 4.0
        if s > cap:
            cost += s - cap
        if s > reach:
            cost += 3.0 * (s - reach)
        if s < g:
            cost += 0.5 * (g - s)
    return cost


def _pair_cost(p1, f1, p2, f2, hand, max_span, comf):
    # Rueckgabe (Kosten, Art); Art ist None, 'under', 'over' oder 'shift'.
    d = p2 - p1
    df = f2 - f1
    a = abs(d)
    if d == 0:
        return (0.5 if df == 0 else 1.0, None)
    if df == 0:
        return (4.0, 'shift' if a > max_span else None)
    # +1: Fingernummern sollen steigen (rechts aufwaerts, links abwaerts)
    expected = 1 if (d > 0) == (hand == 'R') else -1
    g = abs(df)
    cap = comf * g / 4.0
    reach = max_span * g / 4.0
    if df * expected > 0:
        extra = 0.1 * (g - 1)
        if a <= cap:
            return (extra, None)
        if a <= reach:
            return (extra + (a - cap), None)
        return (3.0, 'shift')
    if f2 == 1:
        if a > 8:
            return (3.0, 'shift')
        # Bei sonst gleichwertigen Wegen den kuerzeren Untersatz bevorzugen.
        base = {2: 2.5, 3: 1.5, 4: 1.75, 5: 3.0}[f1]
        return (base + max(0, a - 5), 'under')
    if f1 == 1:
        if a > 8:
            return (3.0, 'shift')
        base = {2: 3.5, 3: 2.0, 4: 2.0, 5: 5.0}[f2]
        return (base + max(0, a - 5), 'over')
    if a > reach:
        return (3.0, 'shift')
    return (6.0, None)


def _step(ev1, f1, ev2, f2, hand, max_span, comf):
    # Zwischen Griffen zaehlt das naechstliegende Tonpaar.
    best = None
    for i, p in enumerate(ev1):
        for j, q in enumerate(ev2):
            k = abs(q - p)
            if best is None or k < best[0]:
                best = (k, i, j)
    return _pair_cost(ev1[best[1]], f1[best[1]], ev2[best[2]], f2[best[2]],
                      hand, max_span, comf)


def _solve(evs, hand, max_span, comf):
    cands = [_candidates(len(e), hand) for e in evs]
    n = len(evs)
    cost = [[_intra(evs[0], c, max_span, comf) for c in cands[0]]]
    back = [None]
    for i in range(1, n):
        row = []
        brow = []
        for c in cands[i]:
            intra = _intra(evs[i], c, max_span, comf)
            best = None
            bj = 0
            for j, pc in enumerate(cands[i - 1]):
                t = _step(evs[i - 1], pc, evs[i], c, hand, max_span, comf)[0]
                v = cost[i - 1][j] + t
                if best is None or v < best:
                    best = v
                    bj = j
            row.append(best + intra)
            brow.append(bj)
        cost.append(row)
        back.append(brow)
    last = min(range(len(cost[-1])), key=lambda x: cost[-1][x])
    path = [0] * n
    path[-1] = last
    for i in range(n - 1, 0, -1):
        path[i - 1] = back[i][path[i]]
    fingers = [cands[i][path[i]] for i in range(n)]
    kinds = [None]
    for i in range(1, n):
        kinds.append(_step(evs[i - 1], fingers[i - 1], evs[i], fingers[i],
                           hand, max_span, comf)[1])
    return fingers, kinds


def suggest(events, hand, max_span, comfortable_span, mode='all'):
    _check(events, hand, max_span, comfortable_span, mode)
    n = len(events)
    issues = [_issue(e, max_span) for e in events]
    result = [{'fingers': [None] * len(e), 'issue': iss}
              for e, iss in zip(events, issues)]
    i = 0
    while i < n:
        if issues[i] is not None:
            i += 1
            continue
        j = i
        while j < n and issues[j] is None:
            j += 1
        evs = [list(e) for e in events[i:j]]
        fingers, kinds = _solve(evs, hand, max_span, comfortable_span)
        for k in range(j - i):
            if mode == 'all' or k == 0 or kinds[k] is not None or len(evs[k]) != len(evs[k-1]):
                result[i + k]['fingers'] = list(fingers[k])
        i = j
    return result
