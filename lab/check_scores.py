"""Local regression checks after building the Mutopia corpus."""
import json
import unittest
from fetch_scores import FOLDER, DEV, TEST
from midi_check import ordered_matches

class ScoreTests(unittest.TestCase):
    def test_separation(self):
        self.assertFalse(set(DEV)&set(TEST))
        self.assertEqual(len(TEST),5)

    def test_alignment_is_ordered(self):
        self.assertEqual(ordered_matches([(60,64),(62,)],[(62,),(60,64)]),1)
        self.assertEqual(ordered_matches([(60,64)],[(60,)]),0)

    def test_real_pages(self):
        for split,ids in [('dev',DEV),('test',TEST)]:
            rows=json.loads((FOLDER/f'audit-{split}.json').read_text())
            self.assertEqual({r['id'] for r in rows},set(ids))
            for r in rows:
                with self.subTest(id=r['id'],page=r['page'],source=r['source']):
                    self.assertEqual(r['expected_staves'],r['staves'])
                    self.assertGreaterEqual(r['positions'],r['expected']*.96)
                    self.assertGreaterEqual(r['positions'],r['found']*.94)
                    self.assertGreaterEqual(r['pitch'],r['expected']*.90)

    def test_preview(self):
        text=(FOLDER/'Notenpruefung.html').read_text(encoding='utf8')
        rows=json.loads((FOLDER/'audit-test.json').read_text())
        self.assertEqual(text.count('<svg'),len(rows))
        self.assertEqual(text.count('<circle'),sum(r['expected']+r['found']-r['positions'] for r in rows))

if __name__=='__main__': unittest.main()
