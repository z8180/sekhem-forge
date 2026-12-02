import os, sys, unittest
sys.path.insert(0, os.path.dirname(__file__))
import score


class T(unittest.TestCase):
    def cur(self, s=100.0):
        return {'score': s, 'tests': 5, 'suites_failed': 0, 'sword': {'MISSED': 0}, 'audit': {'HIGH': 0}}

    def test_unchanged_keeps_previous(self):
        a = score.update(self.cur(), None, 't1')
        self.assertIs(score.update(self.cur(), a, 't2'), a)

    def test_change_appends_history(self):
        a = score.update(self.cur(), None, 't1')
        b = score.update(self.cur(90.0), a, 't2')
        self.assertEqual([h['score'] for h in b['history']], [100.0, 90.0])


if __name__ == '__main__':
    unittest.main()
