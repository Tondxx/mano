"""Regressionstests Dauer/Pausen/Takte mit kleinen synthetischen Bildern (laufen ohne .local)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "packages" / "recognition", ROOT / "lab"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import cv2 as cv
import numpy as np
import durations

G = 12            # Pixel je Notenlinienabstand
C = 80            # Mittellinie
W = 900


def blank(width=W):
    img = np.full((170, width), 255, np.uint8)
    for k in range(5):
        cv.line(img, (10, C + (k - 2) * G), (width - 10, C + (k - 2) * G), 0, 2)
    return img


def head(img, cx, cy, filled=True):
    if filled:
        cv.ellipse(img, (cx, cy), (7, 5), -20, 0, 360, 0, -1)
    else:
        cv.ellipse(img, (cx, cy), (7, 5), -20, 0, 360, 0, 3)
    return dict(x=float(cx), y=float(cy), staff=0, head="s2" if filled else "s1", confidence=1.0)


def stem(img, cx, cy, up=True, length=38):
    x = cx + 6 if up else cx - 6
    cv.line(img, (x, cy), (x, cy - length if up else cy + length), 0, 2)
    return x


def bar(img, x):
    cv.line(img, (x, C - 2 * G), (x, C + 2 * G), 0, 2)


def run(img, heads, **kw):
    return durations.annotate(img, heads, [(float(C), float(G))], **kw)


class HeadTypes(unittest.TestCase):
    def test_quarter_half_whole(self):
        img = blank()
        hs = []
        hs.append(head(img, 60, C + 12, True))
        stem(img, 60, C + 12, True)
        hs.append(head(img, 150, C + 12, False))
        stem(img, 150, C + 12, True)
        hs.append(head(img, 240, C, False))
        hs[-1]["head"] = "s0"
        r = run(img, hs)
        self.assertEqual([n["duration"] for n in r["notes"]], [4, 8, 16])
        self.assertEqual(r["notes"][0]["stem"], "up")

    def test_stem_direction_gives_same_duration(self):
        for up in (True, False):
            img = blank()
            h = head(img, 100, C, False)
            stem(img, 100, C, up)
            self.assertEqual(run(img, [h])["notes"][0]["duration"], 8)

    def test_missing_stem_is_not_a_quarter(self):
        # F2 / A4: hohler Kopf ohne Hals (Klasse Halbe) -> unklar, kein stiller Standardwert
        img = blank()
        h = head(img, 100, C, False)
        n = run(img, [h])["notes"][0]
        self.assertIsNone(n["duration"])
        self.assertLess(n["confidence"], 0.5)
        # gefuellter Kopf ohne Hals ebenfalls unklar
        img = blank()
        h = head(img, 100, C, True)
        n = run(img, [h])["notes"][0]
        self.assertIsNone(n["duration"])


class BeamsFlagsDots(unittest.TestCase):
    def beamed(self, n_beams, count=2):
        img = blank()
        hs = []
        xs = [80 + 40 * i for i in range(count)]
        for x in xs:
            hs.append(head(img, x, C + 12, True))
            stem(img, x, C + 12, True)
        top = C + 12 - 38
        for b in range(n_beams):
            y = top + 3 + 9 * b
            cv.rectangle(img, (xs[0] + 5, y - 3), (xs[-1] + 7, y + 3), 0, -1)
        return img, hs

    def test_eighths_and_sixteenths(self):
        img, hs = self.beamed(1)
        self.assertEqual([n["duration"] for n in run(img, hs)["notes"]], [2, 2])
        img, hs = self.beamed(2)
        self.assertEqual([n["duration"] for n in run(img, hs)["notes"]], [1, 1])

    def test_flag_is_eighth(self):
        img = blank()
        h = head(img, 100, C + 12, True)
        x = stem(img, 100, C + 12, True)
        top = C + 12 - 38
        cv.line(img, (x, top), (x + 11, top + 16), 0, 3)
        self.assertEqual(run(img, [h])["notes"][0]["duration"], 2)

    def test_dot_extends_staccato_does_not(self):
        img = blank()
        h = head(img, 100, C + 12, True)
        stem(img, 100, C + 12, True)
        cv.circle(img, (100 + 18, C + 12 - 6), 2, 0, -1)       # Punkt rechts im Zwischenraum
        r = run(img, [h])
        self.assertEqual(r["notes"][0]["duration"], 6)
        self.assertEqual(r["notes"][0]["dots"], 1)
        img = blank()
        h = head(img, 100, C + 12, True)
        stem(img, 100, C + 12, True)
        cv.circle(img, (100, C + 12 + 14), 2, 0, -1)          # Staccato unter dem Kopf
        self.assertEqual(run(img, [h])["notes"][0]["duration"], 4)

    def test_dur_helper(self):
        self.assertEqual(durations._dur(4, 0, 0), 4)
        self.assertEqual(durations._dur(4, 0, 1), 6)
        self.assertEqual(durations._dur(4, 0, 2), 7)
        self.assertEqual(durations._dur(4, 1, 0), 2)
        self.assertIsNone(durations._dur(4, 2, 1))  # punktierte Sechzehntel: nicht ganzzahlig
        self.assertEqual(durations._dur(8, 0, 1), 12)


class BarsAndRests(unittest.TestCase):
    def measure(self, durs_filled, rest_whole=False):
        img = blank(500)
        hs = []
        x = 70
        for hollow_stem in durs_filled:
            hs.append(head(img, x, C + 12, hollow_stem == "q"))
            stem(img, x, C + 12, True)
            x += 90 if hollow_stem == "h" else 60
        bar(img, 400)
        return img, hs

    def test_complete_measure_is_certain_incomplete_is_not(self):
        img, hs = self.measure(["h", "q", "q"])
        r = run(img, hs, timesig=(4, 4))
        self.assertEqual([n["duration"] for n in r["notes"]], [8, 4, 4])
        m = [m for m in r["measures"] if m["bar"] == 0][0]
        self.assertFalse(m["uncertain"])
        self.assertEqual(m["sums"], {1: 16})
        img, hs = self.measure(["h", "q"])
        r = run(img, hs, timesig=(4, 4))
        m = [m for m in r["measures"] if m["bar"] == 0][0]
        self.assertTrue(m["uncertain"])
        self.assertIn("Summe", m["reason"])
        self.assertTrue(all(n["confidence"] <= 0.5 for n in r["notes"]))

    def test_whole_rest_is_full_measure(self):
        img = blank(500)
        cv.rectangle(img, (150, C - G), (168, C - G + 7), 0, -1)  # haengt an der 2. Linie von oben
        bar(img, 400)
        r = durations.annotate(img, [], [(float(C), float(G))], timesig=(3, 4))
        self.assertEqual(len(r["rests"]), 1)
        self.assertEqual(r["rests"][0]["duration"], 12)

    def test_half_rest_vs_whole_rest(self):
        img = blank(500)
        cv.rectangle(img, (150, C - 7), (168, C), 0, -1)         # sitzt auf der Mittellinie
        r = durations.annotate(img, [], [(float(C), float(G))], timesig=(4, 4))
        self.assertEqual(r["rests"][0]["duration"], 8)

    def test_estimate_timesig(self):
        ms = [dict(incomplete=False, sums={1: 12}) for _ in range(5)] + [dict(incomplete=False, sums={1: 10})]
        self.assertEqual(durations._estimate_timesig(ms), (3, 4))
        self.assertIsNone(durations._estimate_timesig(ms[:2]))


class Timeline(unittest.TestCase):
    def two_measures(self, second):
        img = blank(900)
        hs = []
        for x, h in ((70, False), (160, True), (220, True)):
            hs.append(head(img, x, C + 12, h))
            stem(img, x, C + 12, True)
        bar(img, 300)
        x = 360
        for kind in second:
            hs.append(head(img, x, C + 12, kind == "q"))
            stem(img, x, C + 12, True)
            x += 90 if kind == "h" else 60
        bar(img, 700)
        return img, hs

    def test_onsets_continue_over_bars(self):
        img, hs = self.two_measures(["h", "q", "q"])
        r = run(img, hs, timesig=(4, 4))
        t = durations.timeline(r)
        self.assertEqual([(n["onset"], n["duration"]) for n in t["notes"]],
                         [(0, 8), (8, 4), (12, 4), (16, 8), (24, 4), (28, 4)])
        self.assertEqual(t["total"], 32)

    def test_uncertain_measure_gives_none_not_default(self):
        img, hs = self.two_measures(["h", "q"])            # zweiter Takt unvollstaendig
        r = run(img, hs, timesig=(4, 4))
        t = durations.timeline(r)
        ons = [n["onset"] for n in t["notes"]]
        self.assertEqual(ons[:3], [0, 8, 12])
        self.assertEqual(ons[3:], [None, None])

    def test_unknown_timesig_gives_none(self):
        img, hs = self.two_measures(["h", "q"])
        r = run(img, hs)   # nur zwei Takte: nichts zu schaetzen
        self.assertIsNone(r["timesig"])
        self.assertTrue(all(m["uncertain"] for m in r["measures"]))
        self.assertTrue(all(n["onset"] is None for n in durations.timeline(r)["notes"]))

    def test_legacy_call_with_score_returns_score(self):
        score = {"pages": [], "warnings": []}
        self.assertIs(durations.annotate(score), score)


class RasterPitch(unittest.TestCase):
    """Vorzeichen, Tonart und Tonhoehe im Rasterweg (Verfahren von Claude 2, siehe durations.py)."""

    def sym(self, img, name, x, step):
        """Zeichnet das Mittelwertbild von Schluessel/Vorzeichen so, dass sein Anker auf (x, step) liegt."""
        tpl = durations._pitch_templates()[name]
        l, t, _r, _d = durations._PITCH_BOX[name]
        y = int(round(C - step * G / 2)) + t
        h, w = tpl.shape
        x0 = x - l
        img[y:y + h, x0:x0 + w] = np.minimum(img[y:y + h, x0:x0 + w], np.where(tpl > 127, 0, 255).astype(np.uint8))

    def clef(self, img, name="G"):
        self.sym(img, name, 30, -2 if name == "G" else 2)

    def nh(self, img, x, step):
        return head(img, x, int(round(C - step * G / 2)), True)

    def pitches(self, img, hs):
        return [n["pitch"] for n in run(img, hs, timesig=(4, 4))["notes"]]

    def test_clef_and_pitch(self):
        img = blank()
        self.clef(img)
        self.assertEqual(self.pitches(img, [self.nh(img, 150, 0), self.nh(img, 200, -2)]), [71, 67])  # H4, G4

    def test_bass_clef(self):
        img = blank()
        self.clef(img, "F")
        self.assertEqual(self.pitches(img, [self.nh(img, 150, 0), self.nh(img, 200, 2)]), [50, 53])  # D3, F3

    def test_accidental_lasts_until_barline(self):
        img = blank()
        self.clef(img)
        bar(img, 400)
        self.sym(img, "sharp", 120, 1)
        hs = [self.nh(img, 150, 1), self.nh(img, 230, 1), self.nh(img, 330, -2), self.nh(img, 450, 1)]
        r = run(img, hs, timesig=(4, 4))
        self.assertEqual([n["pitch"] for n in r["notes"]], [73, 73, 67, 72])
        self.assertEqual([n["alter_source"] for n in r["notes"]][:2], ["Versetzung", "Versetzung"])
        self.assertEqual(r["notes"][3]["alter"], 0)

    def test_natural_cancels_accidental(self):
        img = blank()
        self.clef(img)
        self.sym(img, "sharp", 120, 1)
        self.sym(img, "natural", 230, 1)
        self.assertEqual(self.pitches(img, [self.nh(img, 150, 1), self.nh(img, 260, 1)]), [73, 72])

    def test_flat_before_note(self):
        img = blank()
        self.clef(img)
        self.sym(img, "flat", 120, 2)
        self.assertEqual(self.pitches(img, [self.nh(img, 150, 2), self.nh(img, 230, 2)]), [73, 73])

    def test_key_signature_applies_in_all_octaves(self):
        img = blank()
        self.clef(img)
        self.sym(img, "sharp", 70, 4)   # Kreuz auf F5
        r = run(img, [self.nh(img, 200, 4), self.nh(img, 260, -3)], timesig=(4, 4))
        self.assertEqual([n["pitch"] for n in r["notes"]], [78, 66])
        self.assertTrue(all(n["alter_source"] == "Vorzeichnung" for n in r["notes"]))

    def test_without_clef_keeps_given_pitch(self):
        img = blank()
        h = self.nh(img, 150, 0)
        h["pitch"] = 60
        self.assertEqual(self.pitches(img, [h]), [60])




class VectorHelpers(unittest.TestCase):
    """Vektorweg: Hilfsfunktionen ohne PDF (Punktkoordinaten wie im Vektorweg, g = 5)."""
    STAFFS = [(100.0, 5.0, 20.0, 500.0)]

    def test_stem_of_staff_length_is_not_a_barline(self):
        # Kandidaten bei 200 (echter Taktstrich) und 300 (Hals, setzt am Kopf an, Laenge ~ Systemhoehe)
        hg = [dict(x=290.0, size=5.0, staff=0)]  # rechter Kopfrand 290 + 5.9 = 295.9, Hals bei ~295
        got = durations._clean_bars({0: [200.0, 295.5, 400.0]}, hg, self.STAFFS)
        self.assertEqual(got[0], [200.0, 400.0])

    def test_barline_between_notes_stays_and_double_bar_merges(self):
        hg = [dict(x=100.0, size=5.0, staff=0), dict(x=230.0, size=5.0, staff=0)]
        got = durations._clean_bars({0: [20.5, 180.0, 183.0]}, hg, self.STAFFS)
        self.assertEqual(got[0], [180.0])  # Systemanfangsstrich weg, Doppelstrich eins

    def test_repeat_dots_are_not_duration_dots(self):
        dots = [(195.0, 97.5), (195.0, 102.5), (150.0, 97.5)]
        got = durations._drop_repeat_dots(dots, {0: [200.0]}, self.STAFFS)
        self.assertEqual(got, [(150.0, 97.5)])  # einzelner Punkt hinter Note bleibt

    def test_single_dot_next_to_barline_stays(self):
        got = durations._drop_repeat_dots([(195.0, 97.5)], {0: [200.0]}, self.STAFFS)
        self.assertEqual(got, [(195.0, 97.5)])


if __name__ == "__main__":
    unittest.main()
