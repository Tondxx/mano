"""Griffweiten fuer das Handmodell (Python 3.11, nur Standardbibliothek).

Die Spannweiten beschreiben gleichzeitig gespielte Toene (Griffe, siehe
packages/contracts/fingering.md). Nacheinander gespielte Intervalle sind davon
getrennt: Ein Sprung zwischen Einzeltoenen darf groesser sein und wird hier
nicht begrenzt.

Hinweis: Ein Profil ist eine Auswahl, keine Messung der tatsaechlichen Hand.

Invariante (Vertrag): 0 <= comfortable_span <= max_span <= 24 (Halbtoene).
"""

# Name -> (max_span, comfortable_span) in Halbtoenen.
# Begruendung: Die Maximalweite entspricht dem Intervall selbst (grosse Sexte
# 9, Oktave 12, Nonen 14, grosse Dezime 16 Halbtoene), gemessen vom
# tiefsten zum hoechsten Ton eines Griffs mit Daumen und kleinem Finger. Bequem
# ist jeweils etwa 3 Halbtoene weniger, weil die Hand dort noch locker bleibt
# und nicht gedehnt werden muss. Je groesser die Hand, desto weiter die Wahl.
_SPANS = {
    "Sexte": (9, 6),     # kleine Hand: Sexte noch dehnend, kleine Sexte bequem
    "Oktave": (12, 9),   # Standardhand: Oktave maximal, grosse Sexte bequem
    "Neunte": (14, 11),  # groessere Hand: Neunte maximal, Septime/Oktave bequem
    "Zehnte": (16, 13),  # grosse Hand: Dezime maximal, Oktave+ bequem
}

assert all(0 <= c <= m <= 24 for m, c in _SPANS.values())


def spans(name):
    """Liefert (max_span, comfortable_span) in Halbtoenen fuer den Namen.

    Wirft ValueError bei unbekanntem Namen oder wenn name kein str ist.
    """
    if not isinstance(name, str) or name not in _SPANS:
        raise ValueError(f"Unbekannte Griffweite: {name!r}")
    return _SPANS[name]


def profile(left, right):
    """Liefert {'L': {...}, 'R': {...}} mit max_span und comfortable_span.

    Beide Namen werden geprueft (ValueError bei ungueltigem Namen). Das Profil
    ist eine Auswahl, keine Messung der tatsaechlichen Hand.
    """
    result = {}
    for key, name in (("L", left), ("R", right)):
        max_span, comfortable_span = spans(name)
        result[key] = {"max_span": max_span, "comfortable_span": comfortable_span}
    return result
