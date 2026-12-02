import json, os, re, sys, unittest
sys.path.insert(0, os.path.dirname(__file__))
import intel

CASES = os.path.join(intel.OUT, 'cases.json')


class DetectorSelfTest(unittest.TestCase):
    def test_every_detector_fires_on_positive_and_not_on_negative(self):
        for cwe, (name, rx, pos, neg) in intel.DETECTORS.items():
            self.assertTrue(re.search(rx, pos), f'{cwe} {name} is dead (misses its own positive sample)')
            self.assertFalse(re.search(rx, neg), f'{cwe} {name} false-positives on clean sample')

    def test_version_compare(self):
        self.assertTrue(intel.vt('1.10.0') > intel.vt('1.9.9'))

    def test_untrusted_feed_fields_are_filtered(self):
        f = [{'src': 'X', 'id': 'CVE-1; rm -rf /', 'cwes': ['CWE-78'], 'title': 't'},
             {'src': 'X', 'id': 'CVE-2026-0001', 'cwes': ['CWE-78', 'bad'], 'title': 't'}]
        new, _ = intel.make_cases(f, {'cases': []}, '2026-01-01')
        self.assertEqual([c['case'] for c in new], ['class-CWE-78'])
        self.assertEqual(new[0]['ref'], ['CVE-2026-0001'])

    def test_new_cases_not_duplicated(self):
        f = [{'src': 'X', 'id': 'CVE-2026-0001', 'cwes': ['CWE-78']}]
        new, _ = intel.make_cases(f, {'cases': [{'case': 'class-CWE-78'}]}, 'd')
        self.assertEqual(new, [])

    def test_dep_case_logic(self):
        c = {'eco': 'Pub', 'package': 'http', 'version': '9.9.9', 'fixed': ''}
        self.assertTrue(intel.dep_ok(c))


class GeneratedCases(unittest.TestCase):
    """Every case the intel loop ever generated is a permanent regression test on this repo."""
    def test_cases(self):
        cases = json.load(open(CASES)) if os.path.exists(CASES) else []
        for c in cases:
            with self.subTest(case=c['case']):
                if c['kind'] == 'class':
                    self.assertEqual(intel.scan_class(c['cwe']), [], f'{c["cwe"]} pattern present in own source')
                else:
                    self.assertTrue(intel.dep_ok(c), f'{c["package"]} is at an affected version ({c["ref"]})')


if __name__ == '__main__':
    unittest.main()
