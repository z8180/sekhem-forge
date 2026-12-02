import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(__file__))
import dataguard


def run(files):
    return dataguard.check(list(files), read=lambda p: files[p])


class T(unittest.TestCase):
    def test_repo_itself_is_clean(self):
        import subprocess
        files = subprocess.run(['git', 'ls-files'], cwd=dataguard.ROOT, capture_output=True, text=True).stdout.split()
        self.assertEqual(dataguard.check(files), [])

    def test_client_paths_and_secrets_blocked(self):
        for p in ('clients/acme/report.md', 'x/CLIENT_REPORT.md', 'a.evidence.jsonl', 'backup.sfv', 'release.jks', 'router_selfcheck.json', '.env', 'client-assessment-acme.md'):
            self.assertTrue(run({p: '{}'}), p)

    def test_real_authorization_blocked_sample_allowed(self):
        real = json.dumps({'authorization': {'reference': 'CONTRACT-77'}})
        self.assertTrue(run({'scope.json': real}))
        self.assertFalse(run({'assessor/samples/s.json': json.dumps({'authorization': {'reference': 'SAMPLE-1'}})}))

    def test_unmarked_intake_blocked_marked_allowed(self):
        body = json.dumps({'wifi_security': 'WPA2', 'mfa': 'sms'})
        self.assertTrue(run({'intake.json': body}))
        self.assertFalse(run({'intake.json': json.dumps({'_note': 'SYNTHETIC', 'wifi_security': 'WPA2', 'mfa': 'sms'})}))

    def test_unmarked_report_blocked(self):
        self.assertTrue(run({'out/r.md': '# Security assessment report (DRAFT)\nClient: Acme'}))
        self.assertFalse(run({'out/r.md': '# Security assessment report (DRAFT)\nSAMPLE demo data'}))


if __name__ == '__main__':
    unittest.main()
