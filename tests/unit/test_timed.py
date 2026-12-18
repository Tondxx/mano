import importlib.util
import pathlib
import random
import time
import unittest

from timed import suggest_timed

_GW = (pathlib.Path(__file__).resolve().parents[2]
       / "packages" / "hand-model" / "griffweite.py")
_spec = importlib.util.spec_from_file_location("griffweite", _GW)
griffweite = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(griffweite)

KW = {'max_span': 12, 'comfortable_span': 9}


def N(onset, duration, pitch, voice=1):
    return {'onset': onset, 'duration': duration, 'pitch': pitch, 'voice': voice}


def fingers(res):
    return [r['finger'] for r in res]


def run(pitches, step=2):
    return [N(i * step, step, p) for i, p in enumerate(pitches)]


SC = [0, 2, 4, 5, 7, 9, 11, 12]
C_UP = [60 + 12 * (k // 7) + SC[k % 7] for k in range(15)]


class ScaleTests(unittest.TestCase):
    def test_right_up_standard(self):
        f = fingers(suggest_timed(run(C_UP), 'R', **KW))
        self.assertEqual(f, [1, 2, 3, 1, 2, 3, 4, 1, 2, 3, 1, 2, 3, 4, 5])

    def test_right_down_standard(self):
        f = fingers(suggest_timed(run(C_UP[::-1]), 'R', **KW))
        self.assertEqual(f, [5, 4, 3, 2, 1, 3, 2, 1, 4, 3, 2, 1, 3, 2, 1])

    def test_left_up_and_down(self):
        low = [p - 24 for p in C_UP]
        up = fingers(suggest_timed(run(low), 'L', **KW))
        down = fingers(suggest_timed(run(low[::-1]), 'L', **KW))
        self.assertEqual(up[:5], [5, 4, 3, 2, 1])
        for f in up + down:
            self.assertIn(f, (1, 2, 3, 4, 5))
        self.assertEqual(up[-1], 1)
        self.assertEqual(down[0], 1)
        self.assertEqual(down[-1], 5)
        self.assertGreaterEqual(up.count(1), 3)

    def test_five_finger_position(self):
        up = [60, 62, 64, 65, 67, 65, 64, 62, 60]
        self.assertEqual(fingers(suggest_timed(run(up, 1), 'R', **KW)), [1, 2, 3, 4, 5, 4, 3, 2, 1])
        low = [p - 12 for p in up]
        self.assertEqual(fingers(suggest_timed(run(low, 1), 'L', **KW)), [5, 4, 3, 2, 1, 2, 3, 4, 5])


class HeldTests(unittest.TestCase):
    def test_held_finger_not_reused(self):
        notes = [N(0, 16, 60, 2)] + [N(i * 4, 4, p) for i, p in enumerate([64, 67, 65, 64])]
        res = suggest_timed(notes, 'R', **KW)
        held = res[0]['finger']
        self.assertIsNotNone(held)
        self.assertTrue(all(r['finger'] not in (None, held) for r in res[1:]))
        self.assertTrue(all(r['issue'] is None for r in res))

    def test_held_left_hand_melody_above(self):
        notes = [N(0, 16, 64, 2)] + [N(i * 4, 4, p) for i, p in enumerate([55, 57, 55, 52])]
        res = suggest_timed(notes, 'L', **KW)
        held = res[0]['finger']
        self.assertTrue(all(r['finger'] not in (None, held) for r in res[1:]))

    def test_finger_free_after_release(self):
        notes = [N(0, 2, 60, 2), N(0, 2, 64), N(2, 2, 62), N(4, 2, 60)]
        res = suggest_timed(notes, 'R', **KW)
        self.assertTrue(all(r['finger'] is not None for r in res))
        self.assertNotEqual(res[0]['finger'], res[1]['finger'])

    def test_held_plus_far_melody_is_span(self):
        notes = [N(0, 16, 48, 2)] + [N(i * 4, 4, p) for i, p in enumerate([67, 69])]
        res = suggest_timed(notes, 'R', **KW)
        self.assertTrue(all(r['issue'] == 'span' and r['finger'] is None for r in res))

    def test_alberti_bass(self):
        pat = [48, 55, 52, 55]
        notes = [N(i, 1, pat[i % 4]) for i in range(16)]
        res = suggest_timed(notes, 'L', **KW)
        f = fingers(res)
        self.assertTrue(all(x is not None for x in f))
        # gleiche Figur, gleiche Finger (Hand bleibt in der Lage)
        self.assertEqual(f[:4], f[4:8])
        self.assertEqual(f[0], 5)
        self.assertTrue(all(r['issue'] is None for r in res))


class GripTests(unittest.TestCase):
    def test_two_note_grips(self):
        notes = [N(0, 2, 60), N(0, 2, 64), N(2, 2, 62), N(2, 2, 65)]
        res = suggest_timed(notes, 'R', **KW)
        self.assertLess(res[0]['finger'], res[1]['finger'])
        self.assertLess(res[2]['finger'], res[3]['finger'])
        left = suggest_timed(notes, 'L', **KW)
        self.assertGreater(left[0]['finger'], left[1]['finger'])

    def test_black_key_avoids_thumb_and_pinky(self):
        res = suggest_timed([N(0, 1, 66)], 'R', **KW)
        self.assertIn(res[0]['finger'], (2, 3, 4))

    def test_unreachable_is_reported(self):
        res = suggest_timed([N(0, 1, 60), N(0, 1, 76), N(1, 1, 62)], 'R', **KW)
        self.assertEqual(res[0]['issue'], 'span')
        self.assertEqual(res[1]['issue'], 'span')
        self.assertIsNone(res[0]['finger'])
        self.assertIsNone(res[1]['finger'])
        self.assertEqual(res[0]['reason'], 'Griff zu weit für dein Handprofil')
        self.assertIsNone(res[2]['issue'])
        self.assertIsNotNone(res[2]['finger'])

    def test_more_than_five(self):
        res = suggest_timed([N(0, 1, 60 + i) for i in range(6)], 'R', **KW)
        self.assertTrue(all(r['issue'] == 'count' and r['finger'] is None for r in res))
        self.assertEqual(res[0]['reason'], 'Mehr als fünf Töne gleichzeitig')

    def test_more_than_five_via_voices_and_hold(self):
        notes = [N(0, 8, 60, 2), N(0, 8, 62, 3), N(0, 2, 64, 1), N(2, 2, 65, 1),
                 N(2, 2, 66, 1), N(2, 2, 67, 1), N(2, 2, 68, 1)]
        res = suggest_timed(notes, 'R', **KW)
        self.assertEqual([r['issue'] for r in res], [None, None, None, 'count', 'count', 'count', 'count'])

    def test_voices_at_same_onset_share_one_grip(self):
        notes = [N(0, 4, 67, 1), N(0, 4, 60, 2), N(4, 4, 65, 1), N(4, 4, 59, 2)]
        res = suggest_timed(notes, 'R', **KW)
        self.assertLess(res[1]['finger'], res[0]['finger'])
        self.assertLess(res[3]['finger'], res[2]['finger'])

    def test_same_pitch_two_voices_same_finger(self):
        res = suggest_timed([N(0, 2, 60, 1), N(0, 2, 60, 2)], 'R', **KW)
        self.assertEqual(res[0]['finger'], res[1]['finger'])
        self.assertIsNotNone(res[0]['finger'])

    def test_profile_from_griffweite(self):
        sexte = griffweite.spans("Sexte")
        zehnte = griffweite.spans("Zehnte")
        notes = [N(0, 2, 60), N(0, 2, 71)]  # 11 Halbtoene
        small = suggest_timed(notes, 'R', sexte[0], sexte[1])
        big = suggest_timed(notes, 'R', zehnte[0], zehnte[1])
        self.assertEqual(small[0]['issue'], 'span')
        self.assertIsNone(big[0]['issue'])
        self.assertEqual(big[0]['finger'], 1)
        self.assertEqual(big[1]['finger'], 5)


class MissingDataTests(unittest.TestCase):
    def test_onset_none_does_not_break_chain(self):
        notes = [N(0, 1, 60), N(None, 1, 62), N(1, 1, 64)]
        res = suggest_timed(notes, 'R', **KW)
        self.assertIsNone(res[1]['finger'])
        self.assertEqual(res[1]['reason'], 'Rhythmus unsicher')
        self.assertIsNone(res[1]['issue'])
        self.assertIsNotNone(res[0]['finger'])
        self.assertIsNotNone(res[2]['finger'])

    def test_pitch_none(self):
        res = suggest_timed([N(0, 1, None), N(1, 1, 60)], 'R', **KW)
        self.assertEqual(res[0]['reason'], 'Erkennung unsicher')
        self.assertIsNotNone(res[1]['finger'])

    def test_duration_none_means_no_hold(self):
        res = suggest_timed([N(0, None, 60), N(1, None, 62)], 'R', **KW)
        self.assertTrue(all(r['finger'] is not None for r in res))

    def test_empty_and_order(self):
        self.assertEqual(suggest_timed([], 'R', **KW), [])
        notes = [N(4, 2, 67), N(0, 2, 60), N(2, 2, 64)]  # unsortiert
        res = suggest_timed(notes, 'R', **KW)
        sorted_res = suggest_timed(sorted(notes, key=lambda n: n['onset']), 'R', **KW)
        self.assertEqual(fingers(res), [fingers(sorted_res)[2], fingers(sorted_res)[0],
                                        fingers(sorted_res)[1]])
        self.assertEqual(len(res), 3)

    def test_input_untouched_and_keys(self):
        notes = run([60, 62, 64])
        copy = [dict(n) for n in notes]
        res = suggest_timed(notes, 'R', **KW)
        self.assertEqual(notes, copy)
        for r in res:
            self.assertEqual(set(r), {'finger', 'issue', 'reason'})

    def test_invalid_input(self):
        for args in [(run([60]), 'X', 12, 9), (run([60]), 'R', 9, 12), (run([60]), 'R', 12, 9, 'x'),
                     ([N(0, 1, 128)], 'R', 12, 9), ([N(-1, 1, 60)], 'R', 12, 9),
                     ([N(0, 0, 60)], 'R', 12, 9), ('x', 'R', 12, 9)]:
            with self.assertRaises(ValueError):
                suggest_timed(*args)

    def test_old_style_events_raise_typeerror(self):
        # pipeline.fingering faellt bei TypeError auf fingering.suggest zurueck
        with self.assertRaises(TypeError):
            suggest_timed([[60], [62]], 'R', 12, 9)


class MinimalTests(unittest.TestCase):
    def test_minimal_hides_only(self):
        notes = run(C_UP)
        full = suggest_timed(notes, 'R', **KW)
        mini = suggest_timed(notes, 'R', mode='minimal', **KW)
        shown = 0
        for a, b in zip(full, mini):
            if b['finger'] is not None:
                shown += 1
                self.assertEqual(a['finger'], b['finger'])
        self.assertGreater(shown, 0)
        self.assertLess(shown, len(notes))
        self.assertEqual(mini[0]['finger'], full[0]['finger'])

    def test_minimal_keeps_issues(self):
        res = suggest_timed([N(0, 1, 60), N(0, 1, 90)], 'R', mode='minimal', **KW)
        self.assertEqual(res[0]['issue'], 'span')


class SpeedTests(unittest.TestCase):
    def test_page_of_300_notes_under_one_second(self):
        rnd = random.Random(7)
        notes = []
        for i in range(150):
            notes.append(N(i * 2, 2, rnd.randint(60, 72), 1))
            if i % 4 == 0:
                notes.append(N(i * 2, 8, rnd.randint(55, 64), 2))
            else:
                notes.append(N(i * 2, 2, rnd.randint(55, 64), 2))
        t = time.perf_counter()
        res = suggest_timed(notes, 'R', **KW)
        self.assertLess(time.perf_counter() - t, 1.0)
        self.assertEqual(len(res), len(notes))


if __name__ == '__main__':
    unittest.main()
