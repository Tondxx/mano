import importlib.util
import pathlib
import unittest

_PFAD = (pathlib.Path(__file__).resolve().parents[2]
         / "packages" / "hand-model" / "griffweite.py")


def _lade():
    spec = importlib.util.spec_from_file_location("griffweite", _PFAD)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


gw = _lade()


class TestGriffweite(unittest.TestCase):
    def test_import_per_dateipfad(self):
        self.assertTrue(_PFAD.is_file())
        self.assertTrue(callable(gw.spans))
        self.assertTrue(callable(gw.profile))

    def test_werte(self):
        self.assertEqual(gw.spans("Sexte"), (9, 6))
        self.assertEqual(gw.spans("Oktave"), (12, 9))
        self.assertEqual(gw.spans("Neunte"), (14, 11))
        self.assertEqual(gw.spans("Zehnte"), (16, 13))

    def test_invarianten(self):
        for name in ("Sexte", "Oktave", "Neunte", "Zehnte"):
            m, c = gw.spans(name)
            self.assertIsInstance(m, int)
            self.assertIsInstance(c, int)
            self.assertTrue(0 <= c <= m <= 24, name)

    def test_grenzwerte_monoton(self):
        namen = ["Sexte", "Oktave", "Neunte", "Zehnte"]
        werte = [gw.spans(n) for n in namen]
        self.assertEqual(werte, sorted(werte))
        self.assertEqual(min(m for m, _ in werte), 9)
        self.assertEqual(max(m for m, _ in werte), 16)
        for m, c in werte:
            self.assertEqual(m - c, 3)

    def test_fehlerfaelle(self):
        for schlecht in ("Quarte", "", None, 12, "oktave", "OKTAVE",
                         " Oktave", ["Oktave"]):
            with self.subTest(schlecht=schlecht):
                with self.assertRaises(ValueError):
                    gw.spans(schlecht)

    def test_profile_beide_haende(self):
        p = gw.profile("Oktave", "Zehnte")
        self.assertEqual(set(p), {"L", "R"})
        self.assertEqual(p["L"], {"max_span": 12, "comfortable_span": 9})
        self.assertEqual(p["R"], {"max_span": 16, "comfortable_span": 13})

    def test_profile_fehler(self):
        with self.assertRaises(ValueError):
            gw.profile("Quarte", "Oktave")
        with self.assertRaises(ValueError):
            gw.profile("Oktave", None)
        with self.assertRaises(ValueError):
            gw.profile("", "")


if __name__ == "__main__":
    unittest.main()
