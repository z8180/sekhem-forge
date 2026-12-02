import os, sys, unittest
sys.path.insert(0, os.path.dirname(__file__))
import assess, mapping

class T(unittest.TestCase):
    def test_priority_order(self):
        self.assertGreater(mapping.priority('REPO-01', 'FAIL'), mapping.priority('WEB-07', 'FAIL'))
        self.assertEqual(mapping.priority('WEB-03', 'PASS'), 0.0)
        self.assertLess(mapping.priority('POL-01', 'NOT PROVIDED'), mapping.priority('POL-01', 'FAIL'))

    def test_every_emitted_control_is_mapped(self):
        assess.results.clear()
        assess.repo_checks(assess.ROOT); assess.hygiene_checks(assess.ROOT); assess.policy_checks('/nonexistent')
        for r in assess.results:
            self.assertTrue(mapping.lookup(r['id'])['refs'], r['id'])

    def test_exec_summary_counts_and_disclaimer(self):
        assess.results.clear()
        assess.rec('A-1', 't', 'PASS', 'e'); assess.rec('A-2', 't', 'FAIL', 'e', 'fix'); assess.rec('POL-01', 't', 'NOT PROVIDED', 'e')
        t = ' '.join(assess.exec_summary())
        self.assertIn('2 controls were tested', t); self.assertIn('1 controls were not assessed', t)
        self.assertIn('does not show that any system cannot be compromised', t)

if __name__ == '__main__':
    unittest.main()
