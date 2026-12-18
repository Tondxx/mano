import unittest

from fingering import suggest

KW = {'max_span': 12, 'comfortable_span': 9}

C_MAJOR_UP = [[60], [62], [64], [65], [67], [69], [71], [72]]
C_MAJOR_DOWN = [[72], [71], [69], [67], [65], [64], [62], [60]]


def flat(res):
    return [r['fingers'][0] for r in res]


class StructureTests(unittest.TestCase):
    def test_empty_input(self):
        self.assertEqual(suggest([], 'R', **KW), [])

    def test_shape_and_input_untouched(self):
        ev = [[60], [64, 67], [62]]
        copy = [list(e) for e in ev]
        res = suggest(ev, 'R', **KW)
        self.assertEqual(ev, copy)
        self.assertEqual(len(res), 3)
        for e, r in zip(ev, res):
            self.assertEqual(len(r['fingers']), len(e))
            self.assertIn('issue', r)

    def test_invalid_input_raises(self):
        bad = [
            dict(events=[[60]], hand='X'),
            dict(events=[[60]], hand='R', mode='x'),
            dict(events=[[64, 60]], hand='R'),
            dict(events=[[60, 60]], hand='R'),
            dict(events=[[128]], hand='R'),
            dict(events=[[-1]], hand='R'),
            dict(events=[[]], hand='R'),
            dict(events=[[True]], hand='R'),
            dict(events=[[60.0]], hand='R'),
            dict(events='abc', hand='R'),
            dict(events=[[60]], hand='R', max_span=25),
            dict(events=[[60]], hand='R', max_span=5, comfortable_span=6),
            dict(events=[[60]], hand='R', comfortable_span=-1),
        ]
        for case in bad:
            args = dict(KW)
            args.update(case)
            with self.assertRaises(ValueError):
                suggest(**args)


class MelodyTests(unittest.TestCase):
    def check_thumb_under(self, fingers):
        drops = [i for i in range(len(fingers) - 1) if fingers[i + 1] < fingers[i]]
        self.assertTrue(drops)
        for i in drops:
            self.assertEqual(fingers[i + 1], 1)
        for f in fingers:
            self.assertIn(f, (1, 2, 3, 4, 5))

    def test_right_hand_scale_up_uses_thumb_under(self):
        self.check_thumb_under(flat(suggest(C_MAJOR_UP, 'R', **KW)))

    def test_left_hand_scale_down_uses_thumb_under(self):
        self.check_thumb_under(flat(suggest(C_MAJOR_DOWN, 'L', **KW)))

    def test_direction_right_up_and_down(self):
        up = flat(suggest([[60], [62], [64]], 'R', **KW))
        self.assertTrue(up[0] < up[1] < up[2])
        down = flat(suggest([[64], [62], [60]], 'R', **KW))
        self.assertTrue(down[0] > down[1] > down[2])

    def test_direction_left_mirrored(self):
        up = flat(suggest([[48], [50], [52]], 'L', **KW))
        self.assertTrue(up[0] > up[1] > up[2])
        down = flat(suggest([[52], [50], [48]], 'L', **KW))
        self.assertTrue(down[0] < down[1] < down[2])

    def test_repeated_note_gets_fingers(self):
        res = suggest([[60], [60]], 'R', **KW)
        self.assertTrue(all(r['fingers'][0] in (1, 2, 3, 4, 5) for r in res))


class JumpAndOctaveTests(unittest.TestCase):
    def test_sequential_octave_is_no_problem(self):
        res = suggest([[60], [72]], 'R', **KW)
        self.assertEqual([r['issue'] for r in res], [None, None])
        self.assertNotIn(None, flat(res))

    def test_simultaneous_octave_at_limit(self):
        self.assertEqual(suggest([[60, 72]], 'R', **KW),
                         [{'fingers': [1, 5], 'issue': None}])
        self.assertEqual(suggest([[60, 72]], 'L', **KW),
                         [{'fingers': [5, 1], 'issue': None}])

    def test_simultaneous_beyond_octave_is_span(self):
        for hand in ('R', 'L'):
            self.assertEqual(suggest([[60, 73]], hand, **KW),
                             [{'fingers': [None, None], 'issue': 'span'}])

    def test_same_interval_sequential_is_allowed(self):
        res = suggest([[60], [73]], 'R', **KW)
        self.assertEqual([r['issue'] for r in res], [None, None])
        self.assertNotIn(None, flat(res))

    def test_big_jump_between_single_notes(self):
        res = suggest([[60], [62], [64], [84]], 'R', **KW)
        self.assertEqual([r['issue'] for r in res], [None] * 4)
        self.assertNotIn(None, flat(res))

    def test_small_hand_limit(self):
        res = suggest([[60, 66]], 'R', max_span=5, comfortable_span=4)
        self.assertEqual(res[0]['issue'], 'span')


class ChordTests(unittest.TestCase):
    def test_triad_right(self):
        self.assertEqual(suggest([[60, 64, 67]], 'R', **KW),
                         [{'fingers': [1, 3, 5], 'issue': None}])

    def test_triad_left(self):
        self.assertEqual(suggest([[48, 52, 55]], 'L', **KW),
                         [{'fingers': [5, 3, 1], 'issue': None}])

    def test_five_notes_use_all_fingers(self):
        self.assertEqual(suggest([[60, 62, 64, 65, 67]], 'R', **KW)[0]['fingers'],
                         [1, 2, 3, 4, 5])
        self.assertEqual(suggest([[60, 62, 64, 65, 67]], 'L', **KW)[0]['fingers'],
                         [5, 4, 3, 2, 1])

    def test_six_notes_is_count(self):
        res = suggest([[60, 62, 64, 65, 67, 69]], 'R', **KW)
        self.assertEqual(res, [{'fingers': [None] * 6, 'issue': 'count'}])

    def test_count_wins_over_span(self):
        res = suggest([[0, 10, 20, 30, 40, 50]], 'L', **KW)
        self.assertEqual(res[0]['issue'], 'count')

    def test_wide_triad_is_span(self):
        res = suggest([[60, 64, 73]], 'R', **KW)
        self.assertEqual(res, [{'fingers': [None] * 3, 'issue': 'span'}])

    def test_chord_between_melody_notes(self):
        res = suggest([[60], [64, 67], [62]], 'R', **KW)
        self.assertEqual([r['issue'] for r in res], [None, None, None])
        self.assertEqual(len(res[1]['fingers']), 2)
        self.assertNotIn(None, res[1]['fingers'])
        self.assertTrue(res[1]['fingers'][0] < res[1]['fingers'][1])


class MinimalModeTests(unittest.TestCase):
    def test_change_into_and_out_of_chord_is_visible(self):
        events = [[60], [62], [64,67], [65,69], [67]]
        for hand in ('R','L'):
            full = suggest(events, hand, **KW)
            mini = suggest(events, hand, mode='minimal', **KW)
            for i in (2,4):
                self.assertEqual(full[i], mini[i])

    def test_isolated_c_major_reference(self):
        for hand, expected in [('R', [1,2,3,1,2,3,4,5]), ('L', [5,4,3,2,1,3,2,1])]:
            for step in (1, -1):
                with self.subTest(hand=hand, step=step):
                    self.assertEqual(flat(suggest(C_MAJOR_UP[::step], hand, **KW)), expected[::step])

    def test_minimal_never_changes_choice(self):
        full = suggest(C_MAJOR_UP, 'R', **KW)
        mini = suggest(C_MAJOR_UP, 'R', mode='minimal', **KW)
        for f, m in zip(full, mini):
            self.assertEqual(f['issue'], m['issue'])
            if m['fingers'][0] is not None:
                self.assertEqual(f['fingers'], m['fingers'])

    def test_minimal_shows_start_and_thumb_under(self):
        full = flat(suggest(C_MAJOR_UP, 'R', **KW))
        mini = flat(suggest(C_MAJOR_UP, 'R', mode='minimal', **KW))
        self.assertIsNotNone(mini[0])
        for i in range(len(full) - 1):
            if full[i + 1] < full[i]:
                self.assertIsNotNone(mini[i + 1])
        self.assertIn(None, mini)

    def test_minimal_shows_jump_and_hides_plain_steps(self):
        mini = suggest([[60], [62], [64], [84]], 'R', mode='minimal', **KW)
        got = [r['fingers'][0] is not None for r in mini]
        self.assertEqual(got, [True, False, False, True])

    def test_minimal_keeps_problems_and_restarts_after_them(self):
        ev = [[60], [60, 80], [62]]
        mini = suggest(ev, 'R', mode='minimal', **KW)
        self.assertEqual(mini[1], {'fingers': [None, None], 'issue': 'span'})
        self.assertIsNotNone(mini[0]['fingers'][0])
        self.assertIsNotNone(mini[2]['fingers'][0])


if __name__ == '__main__':
    unittest.main()
