import json, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'sentinel'))
sys.path.insert(0, os.path.dirname(__file__))
import assess

class T(unittest.TestCase):
    def test_out_of_scope_refused(self):
        with self.assertRaises(SystemExit) as c:
            assess.web_checks('https://example.org/', {'web': ['https://z8180.github.io/sekhem-forge/']})
        self.assertIn('REFUSED', str(c.exception))

    def test_policy_logic(self):
        import tempfile
        p = tempfile.mktemp(suffix='.json'); json.dump({'mfa_enforced_all_admins': True, 'password_min_length': 8}, open(p, 'w'))
        assess.results.clear(); assess.policy_checks(p)
        st = {r['id']: r['status'] for r in assess.results}
        self.assertEqual(st['POL-01'], 'ATTESTED-PASS'); self.assertEqual(st['POL-02'], 'ATTESTED-FAIL'); self.assertEqual(st['POL-03'], 'NOT PROVIDED')

    def test_report_never_claims_unhackable(self):
        import tempfile
        assess.results.clear(); assess.rec('X-1', 't', 'PASS', 'e')
        o = tempfile.mktemp(suffix='.md'); assess.report({'client': 'c', 'authorized_by': 'a', 'date': 'd', 'web': []}, o)
        t = open(o).read().lower()
        self.assertIn('does not', t); self.assertIn('what was and was not tested', t)
        self.assertNotIn('is unhackable', t); self.assertNotIn('fully secure', t)

if __name__ == '__main__':
    unittest.main(verbosity=2)
