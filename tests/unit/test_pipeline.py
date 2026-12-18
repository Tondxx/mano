import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "packages" / "recognition", ROOT / "packages" / "fingering-engine", ROOT / "lab"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np
import pipeline

PROFILE = {"R": {"max": 12, "comfortable": 9}, "L": {"max": 12, "comfortable": 9}}


def note(i, x, pitch, staff=0, conf=1.0, y=100.0, onset=None):
    return dict(id=f"p0n{i}", x=x, y=y, staff=staff, pitch=pitch, onset=onset, duration=None,
                voice=1, confidence=conf, uncertain=pitch is None or conf < 0.9)


def score(notes, staves=((0, "R"), (1, "L"))):
    return dict(id="abc", title="t", warnings=[], pages=[dict(
        index=0, image="/api/pages/abc/0.png", width=100, height=100, method="vector",
        staves=[dict(index=i, top=0.0, bottom=10.0, hand=h) for i, h in staves], notes=notes)])


def fake_pages(_path):
    gray = np.full((200, 300), 255, np.uint8)
    raw = [dict(staff=0, x=10.0, y=50.0, gap=12.0, pitch=60),
           dict(staff=0, x=12.0, y=44.0, gap=12.0, pitch=64),   # gleichzeitig (dx < 0,6 gap)
           dict(staff=0, x=60.0, y=40.0, gap=12.0, pitch=None),  # unbekannt
           dict(staff=1, x=10.0, y=150.0, gap=12.0, pitch=48, confidence=0.5),
           dict(staff=2, x=20.0, y=190.0, gap=12.0, pitch=55)]
    yield dict(gray=gray, notes=raw, staves=[(50.0, 12.0), (150.0, 12.0), (190.0, 12.0)],
               method="vector", hint=None)


class RecognizeTest(unittest.TestCase):
    """Ohne Dauererkennung (Rueckfall): Einsaetze aus der x-Reihenfolge, mit Warnung."""

    def run_recognize(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pipeline, "_read_pages", fake_pages), \
                mock.patch.object(pipeline, "_durations", return_value=None):
            s = pipeline.recognize(Path(d) / "Stück.pdf", Path(d) / "out", "abc123")
            self.assertTrue((Path(d) / "out" / "0.png").is_file())
        return s

    def test_structure(self):
        s = self.run_recognize()
        self.assertEqual(s["id"], "abc123")
        self.assertEqual(s["title"], "Stück")
        pg = s["pages"][0]
        self.assertEqual(pg["image"], "/api/pages/abc123/0.png")
        self.assertEqual((pg["width"], pg["height"]), (300, 200))
        self.assertEqual([x["hand"] for x in pg["staves"]], ["R", "L", "R"])
        self.assertEqual(pg["staves"][0]["top"], 26.0)
        self.assertNotIn("gap", pg["staves"][0])
        self.assertEqual([n["id"] for n in pg["notes"]], ["p0n0", "p0n1", "p0n2", "p0n3", "p0n4"])
        self.assertTrue(all(n["voice"] == 1 and n["duration"] is None for n in pg["notes"]))

    def test_uncertain_rule(self):
        n = self.run_recognize()["pages"][0]["notes"]
        self.assertFalse(n[0]["uncertain"])
        self.assertIsNone(n[2]["pitch"])
        self.assertTrue(n[2]["uncertain"])
        self.assertTrue(n[3]["uncertain"])  # confidence 0.5

    def test_onset_estimation(self):
        s = self.run_recognize()
        n = s["pages"][0]["notes"]
        self.assertEqual(n[0]["onset"], n[1]["onset"])
        self.assertEqual(n[2]["onset"], n[0]["onset"] + 1)
        self.assertEqual(n[3]["onset"], 0)  # linke Hand zaehlt eigen
        self.assertEqual(n[4]["onset"], 2)  # zweites rechtes System setzt fort
        self.assertTrue(any("geschätzt" in w for w in s["warnings"]))
        self.assertTrue(all(x["rhythm_uncertain"] for x in n))

    def test_missing_models(self):
        with mock.patch.object(pipeline, "HEAD_MODEL", Path("/nicht/da.npz")):
            with self.assertRaises(pipeline.RecognitionError):
                pipeline._require_models()

    def test_missing_file(self):
        with self.assertRaises(pipeline.RecognitionError):
            list(pipeline._read_pages(Path("/gibt/es/nicht.pdf")))


class FakeDurations:
    """Ersatz fuer durations: Seite 0 hat 2 Takte (4/4, zweiter unsicher), Seite 1 einen sicheren Takt.
    Je Kopf: Viertel, Stimme 2 fuer die letzte Note; die Aufrufparameter werden mitgeschrieben."""

    def __init__(self, fail_on=None):
        self.calls = []
        self.fail_on = fail_on

    def annotate(self, page_image, heads, staves, page=None, scale=3.0, timesig=None, pickup_ok=False):
        if self.fail_on is not None and len(self.calls) == self.fail_on:
            raise RuntimeError("kaputt")
        self.calls.append(dict(image=page_image, page=page, timesig=timesig, pickup_ok=pickup_ok, n=len(heads)))
        first = len(self.calls) == 1
        notes = []
        for i, h in enumerate(heads):
            notes.append(dict(index=i, duration=4, voice=2 if i == len(heads) - 1 else 1, confidence=1.0,
                              staff=h["staff"], x=h["x"], chord=i, bar=0 if (first and i < 3) or not first else 1,
                              grace=False))
        measures = [dict(staff=0, bar=0, expected=16, sums={1: 16}, uncertain=False, pickup=False)]
        if first:
            measures.append(dict(staff=0, bar=1, expected=16, sums={1: 8}, uncertain=True, pickup=False))
        return dict(notes=notes, rests=[dict(staff=0, x=1.0, duration=4, voice=1, bar=0, confidence=1.0)],
                    measures=measures, timesig=(4, 4), timesig_source="parameter", bars={})

    def timeline(self, res, staves=None):
        for n in res["notes"]:
            n["onset"] = None if n["bar"] == 1 else 4 * n["index"]
        total = 32 if len(res["measures"]) == 2 else 16
        return dict(notes=[], rests=[], total=total,
                    measures=[dict(pair=0, bar=m["bar"], start=0, length=16, uncertain=m["uncertain"])
                              for m in res["measures"]])


def fake_two_pages(_path):
    gray = np.full((200, 300), 255, np.uint8)
    for k in range(2):
        raw = [dict(staff=0, x=10.0 + 40 * i, y=50.0, gap=12.0, pitch=60 + i) for i in range(4)]
        yield dict(gray=gray, notes=raw, staves=[(50.0, 12.0), (150.0, 12.0)], method="vector", hint=None,
                   page="PDFSEITE%d" % k)


class RecognizeDurationsTest(unittest.TestCase):
    def run_recognize(self, fake, pages=fake_two_pages):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pipeline, "_read_pages", pages), \
                mock.patch.object(pipeline, "_durations", return_value=fake):
            return pipeline.recognize(Path(d) / "x.pdf", Path(d) / "out", "abc")

    def test_calls_and_onsets_continue_over_pages(self):
        fake = FakeDurations()
        s = self.run_recognize(fake)
        self.assertEqual([c["page"] for c in fake.calls], ["PDFSEITE0", "PDFSEITE1"])  # Vektorweg: Seite statt Bild
        self.assertTrue(all(c["image"] is None for c in fake.calls))
        self.assertEqual([c["pickup_ok"] for c in fake.calls], [True, False])
        self.assertEqual([c["timesig"] for c in fake.calls], [None, (4, 4)])  # Taktart wird weitergegeben
        p0, p1 = s["pages"][0]["notes"], s["pages"][1]["notes"]
        self.assertEqual([n["onset"] for n in p0], [0, 4, 8, None])
        self.assertEqual([n["onset"] for n in p1], [32, 36, 40, 44])  # Seitenoffset = Summe der Takte davor
        self.assertEqual([n["duration"] for n in p0], [4, 4, 4, 4])
        self.assertEqual([n["voice"] for n in p0], [1, 1, 1, 2])
        self.assertEqual([n["rhythm_uncertain"] for n in p0], [False, False, False, True])
        self.assertFalse(p0[3]["uncertain"])  # Rhythmus unsicher ist keine Erkennungsunsicherheit
        self.assertEqual(len(p0), 4)  # Pausen werden nicht als Noten ausgegeben

    def test_warning_counts_bars(self):
        s = self.run_recognize(FakeDurations())
        self.assertIn("1 Takt: Rhythmus unsicher, dort keine Fingersätze.", s["warnings"])
        self.assertFalse(any("geschätzt" in w for w in s["warnings"]))

    def test_failure_falls_back_with_warning(self):
        s = self.run_recognize(FakeDurations(fail_on=0))
        self.assertTrue(any("Seite 1" in w and "fehlgeschlagen" in w for w in s["warnings"]))
        p0, p1 = s["pages"][0]["notes"], s["pages"][1]["notes"]
        self.assertTrue(all(n["onset"] is not None and n["rhythm_uncertain"] for n in p0))
        self.assertTrue(all(n["duration"] is None for n in p0))
        self.assertLess(max(n["onset"] for n in p0), min(n["onset"] for n in p1))

    def test_real_module_runs_on_blank_page(self):
        s = self.run_recognize(__import__("durations"), pages=fake_pages)
        notes = s["pages"][0]["notes"]
        self.assertEqual(len(notes), 5)
        self.assertTrue(all("rhythm_uncertain" in n for n in notes))


def skewed_sheet():
    """Synthetisches Foto: weisses Blatt mit Notenlinien, perspektivisch verzerrt auf dunklem Grund."""
    import cv2 as cv
    w, h = 600, 800
    sheet = np.full((h, w), 235, np.uint8)
    for top in (150, 300, 450, 600):
        for k in range(5):
            cv.line(sheet, (30, top + 8 * k), (w - 30, top + 8 * k), 20, 1)
    cv.circle(sheet, (200, 175), 6, 0, -1)  # Markierung bei Blattpunkt (200, 175)
    canvas = np.full((h + 200, w + 200), 40, np.uint8)
    canvas[100:100 + h, 100:100 + w] = sheet
    src = np.float32([[100, 100], [100 + w, 100], [100 + w, 100 + h], [100, 100 + h]])
    dst = src + np.float32([[25, 15], [-30, 30], [-10, -20], [20, -15]])
    m = cv.getPerspectiveTransform(src, dst)
    photo = cv.warpPerspective(canvas, m, (w + 200, h + 200), borderValue=40)
    photo = cv.GaussianBlur(photo, (3, 3), 0)
    return photo, m


class RasterDisplayTest(unittest.TestCase):
    def test_display_view_straightens_sheet(self):
        photo, m = skewed_sheet()
        view = pipeline._display_view(photo)
        self.assertIsNotNone(view)
        page, matrix, bands = view
        self.assertLessEqual(page.shape[1], pipeline.MAX_PAGE_WIDTH)
        # kein dunkler Hintergrundrand mehr: Ecken und Raender sind hell
        self.assertGreater(np.median(page[[2, -3], :]), 200)
        self.assertGreater(np.median(page[:, [2, -3]]), 200)
        self.assertEqual(len(bands), 4)
        # Linien sind waagerecht: Systemmitten liegen mit gleichem Abstand untereinander
        centers = [c for c, _ in bands]
        diffs = np.diff(centers)
        self.assertLess(np.ptp(diffs), 0.12 * np.mean(diffs))
        # Markierungspunkt: Fotoposition ueber die exakte Matrix muss im Anzeigebild auf dem dunklen Punkt liegen
        d = m @ [300.0, 275.0, 1.0]
        pt = pipeline._to_display([dict(x=float(d[0] / d[2]), y=float(d[1] / d[2]))], matrix)[0]
        x, y = round(pt["x"]), round(pt["y"])
        self.assertLess(page[y - 1:y + 2, x - 1:x + 2].mean(), 90)

    def test_coordinates_follow_matrix(self):
        photo, m = skewed_sheet()
        mid_in_photo = m @ [400.0, 375.0, 1.0]
        page, matrix, bands = pipeline._display_view(photo)
        # Der Mittelpunkt (300, 275) des Blatts liegt zwischen System 1 und 2 im Foto-Koordinatensystem.
        notes = pipeline._to_display([dict(x=float(mid_in_photo[0] / mid_in_photo[2]),
                                           y=float(mid_in_photo[1] / mid_in_photo[2]), gap=8.0)], matrix)
        n = notes[0]
        self.assertTrue(0 < n["x"] < page.shape[1] and 0 < n["y"] < page.shape[0])
        # Zwischen den Systemen 0 und 1: oberhalb der Mitte von System 1, unterhalb von System 0
        self.assertGreater(n["y"], bands[0][0])
        self.assertLess(n["y"], bands[1][0])
        # gap wird mit abgebildet (Blatt ist etwa im Massstab 1:1)
        self.assertAlmostEqual(n["gap"], bands[0][1], delta=2.0)

    def test_no_sheet_keeps_original_and_warns(self):
        photo = np.full((300, 400), 128, np.uint8)  # keine Blattkante, keine Linien
        raw = [dict(staff=0, x=10.0, y=20.0, gap=8.0, pitch=60)]
        fake_rp = mock.Mock(read_image=mock.Mock(return_value=(raw, 1)))
        with mock.patch.object(pipeline, "_require_models"), \
                mock.patch.dict(sys.modules, {"raster_pitch": fake_rp}):
            notes, staves, hint, page = pipeline._raster_page(photo)
        self.assertIs(page, photo)
        self.assertEqual(hint, pipeline.NO_SHEET_WARNING)
        self.assertEqual((notes[0]["x"], notes[0]["y"]), (10.0, 20.0))


class FingeringTest(unittest.TestCase):
    def test_c_major(self):
        ns = [note(i, 10 + 20 * i, p, onset=i) for i, p in enumerate([60, 62, 64, 65, 67])]
        out = pipeline.fingering(score(ns), PROFILE)
        self.assertEqual(set(out), {n["id"] for n in ns})
        self.assertTrue(all(o["finger"] in (1, 2, 3, 4, 5) and o["issue"] is None for o in out.values()))

    def test_span(self):
        ns = [note(0, 10, 60, onset=0), note(1, 10, 76, onset=0)]
        out = pipeline.fingering(score(ns), PROFILE)
        for k in ("p0n0", "p0n1"):
            self.assertIsNone(out[k]["finger"])
            self.assertEqual(out[k]["issue"], "span")
            self.assertEqual(out[k]["reason"], "Griff zu weit für dein Handprofil")

    def test_count(self):
        ns = [note(i, 10, 60 + i, onset=0) for i in range(6)]
        out = pipeline.fingering(score(ns), PROFILE)
        self.assertTrue(all(o["issue"] == "count" and o["finger"] is None for o in out.values()))
        self.assertEqual(out["p0n0"]["reason"], "Mehr als fünf Töne gleichzeitig")

    def test_uncertain_null(self):
        ns = [note(0, 10, 60, onset=0), note(1, 30, 62, conf=0.5, onset=1), note(2, 50, None, onset=2)]
        out = pipeline.fingering(score(ns), PROFILE)
        self.assertIsNotNone(out["p0n0"]["finger"])
        for k in ("p0n1", "p0n2"):
            self.assertEqual(out[k], dict(finger=None, issue=None, reason="Erkennung unsicher"))

    def test_duplicate_pitch_and_left_hand(self):
        ns = [note(0, 10, 60, onset=0), note(1, 10, 60, onset=0),
              note(2, 10, 40, staff=1, onset=0), note(3, 30, 43, staff=1, onset=1)]
        out = pipeline.fingering(score(ns), PROFILE)
        self.assertEqual(out["p0n0"]["finger"], out["p0n1"]["finger"])
        self.assertIsNotNone(out["p0n2"]["finger"])
        self.assertIsNotNone(out["p0n3"]["finger"])

    def test_held_note_and_uncertain_rhythm(self):
        ns = [note(0, 10, 60, onset=0), note(1, 30, 64, onset=4), note(2, 50, 62, onset=None)]
        ns[0]["duration"] = 16
        out = pipeline.fingering(score(ns), PROFILE)
        self.assertIsNotNone(out["p0n0"]["finger"])
        self.assertIsNotNone(out["p0n1"]["finger"])
        self.assertEqual(out["p0n2"], dict(finger=None, issue=None, reason="Rhythmus unsicher"))

    def test_fallback_without_timed(self):
        ns = [note(i, 10 + 20 * i, p, onset=i) for i, p in enumerate([60, 62, 64, 65, 67])]
        with mock.patch.object(pipeline, "_engine", return_value=None):
            out = pipeline.fingering(score(ns), PROFILE)
        self.assertTrue(all(o["finger"] in (1, 2, 3, 4, 5) for o in out.values()))

    def test_minimal_mode(self):
        ns = [note(i, 10 + 20 * i, 60 + i, onset=i) for i in range(4)]
        out = pipeline.fingering(score(ns), PROFILE, "minimal")
        self.assertEqual(set(out), {n["id"] for n in ns})


class CorrectionsTest(unittest.TestCase):
    def test_apply(self):
        ns = [note(0, 10, 60, conf=0.4), note(1, 30, 62), note(2, 50, None)]
        s = score(ns)
        new = pipeline.apply_corrections(s, {"p0n0": {"pitch": 61}, "p0n1": {"deleted": True},
                                             "p0n2": {"pitch": 64}})
        got = new["pages"][0]["notes"]
        self.assertEqual([n["id"] for n in got], ["p0n0", "p0n2"])
        self.assertEqual((got[0]["pitch"], got[0]["confidence"], got[0]["uncertain"]), (61, 1.0, False))
        self.assertFalse(got[1]["uncertain"])
        self.assertEqual(len(s["pages"][0]["notes"]), 3)  # Original unveraendert

    def test_invalid_pitch(self):
        with self.assertRaises(ValueError):
            pipeline.apply_corrections(score([note(0, 1, 60)]), {"p0n0": {"pitch": 200}})


if __name__ == "__main__":
    unittest.main()
