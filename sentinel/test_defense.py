import os, subprocess, sys, json, tempfile, shutil, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

def run(cmd, cwd, env=None):
    e = dict(os.environ, **(env or {}))
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=e)

class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        shutil.copytree(os.path.join(REPO, 'sentinel'), os.path.join(self.d, 'sentinel'))
        shutil.copytree(os.path.join(REPO, 'canary'), os.path.join(self.d, 'canary'))
        os.makedirs(os.path.join(self.d, '.github', 'workflows'))
        open(os.path.join(self.d, '.github', 'workflows', 'a.yml'), 'w').write('name: a\non: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - run: echo ok\n')
        run([sys.executable, 'sentinel/check.py', '--rebaseline'], self.d)
    def tearDown(self): shutil.rmtree(self.d)

    def test_clean_state_passes(self):
        r = run([sys.executable, 'sentinel/check.py'], self.d)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_canary_modification_is_crit(self):
        p = os.path.join(self.d, 'canary', os.listdir(os.path.join(self.d, 'canary'))[0])
        open(p, 'a').write('x')
        r = run([sys.executable, 'sentinel/check.py'], self.d)
        self.assertEqual(r.returncode, 1); self.assertIn('CRIT', r.stdout)
        alerts = json.load(open(os.path.join(self.d, 'sentinel', 'ALERTS.json')))['alerts']
        self.assertEqual(alerts[0]['level'], 'crit')
        r2 = run([sys.executable, 'sentinel/check.py'], self.d)  # same finding is not re-alerted
        self.assertIn('0 new alerts', r2.stdout)

    def test_canary_delete_is_crit(self):
        d = os.path.join(self.d, 'canary'); os.remove(os.path.join(d, os.listdir(d)[0]))
        self.assertEqual(run([sys.executable, 'sentinel/check.py'], self.d).returncode, 1)

    def test_workflow_change_is_warn(self):
        open(os.path.join(self.d, '.github', 'workflows', 'a.yml'), 'a').write('# edit\n')
        r = run([sys.executable, 'sentinel/check.py'], self.d)
        self.assertEqual(r.returncode, 0); self.assertIn('WARN', r.stdout)

    def test_unknown_pusher_is_crit(self):
        r = run([sys.executable, 'sentinel/check.py'], self.d, {'GITHUB_EVENT_NAME': 'push', 'GITHUB_ACTOR': 'mallory', 'GITHUB_SHA': 'abc12345'})
        self.assertEqual(r.returncode, 1); self.assertIn('unknown account', r.stdout)

    def test_audit_finds_planted_secret_and_bad_workflow(self):
        fake = 'ghp_' + 'A1b2C3d4' * 5
        open(os.path.join(self.d, 'leak.txt'), 'w').write('token = ' + fake + '\n')
        open(os.path.join(self.d, '.github', 'workflows', 'bad.yml'), 'w').write('on: pull_request_target\npermissions: write-all\njobs:\n  j:\n    steps:\n      - run: echo ${{ github.event.issue.title }}\n')
        r = run([sys.executable, 'sentinel/audit.py'], self.d)
        self.assertEqual(r.returncode, 1)
        for k in ('secret:github-token', 'workflow:pull_request_target', 'workflow:write-all', 'workflow:script-injection'):
            self.assertIn(k, r.stdout)
        self.assertNotIn(fake, r.stdout)  # never prints the secret value

    def test_audit_ignores_canary_dir(self):
        r = run([sys.executable, 'sentinel/audit.py'], self.d)
        self.assertNotIn('canary/', r.stdout)

if __name__ == '__main__':
    unittest.main(verbosity=2)


class WorkflowPermissionsRegression(unittest.TestCase):
    """Every workflow must declare a permissions block (job-level or top-level), and workflows that never push/release must be read-only."""
    def test_all_workflows_declare_permissions_and_non_writers_are_read_only(self):
        import re
        d = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.github', 'workflows')
        for f in sorted(os.listdir(d)):
            t = open(os.path.join(d, f)).read()
            self.assertEqual(len(re.findall(r'(?m)^permissions:', t)), 1, f'{f}: needs exactly one top-level permissions block')
            writes = re.search(r'git push|gh release|gh pr |contents: write', t)
            if not writes:
                self.assertIn('contents: read', t, f'{f}: does not write, so it must be read-only')
