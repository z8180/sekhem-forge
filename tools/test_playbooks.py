import glob, os, unittest

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'playbooks')
SECTIONS = ['## Understand', '## Plan', '## Build', '## Test', '## Review', '## Deliver', '## Gates']
GATES = ['Free tools only', 'Tests pass before anything goes to approval', "approval tap before any merge", 'No client data', 'No offensive action']


class T(unittest.TestCase):
    def test_every_playbook_complete(self):
        files = [f for f in glob.glob(os.path.join(D, '*.md')) if not os.path.basename(f).startswith(('_', 'README'))]
        self.assertGreaterEqual(len(files), 6)
        for f in files:
            t = open(f, encoding='utf-8').read()
            for s in SECTIONS + GATES:
                self.assertIn(s, t, f'{os.path.basename(f)} missing {s}')

    def test_spec_template(self):
        t = open(os.path.join(D, '_spec-template.md'), encoding='utf-8').read()
        for k in ('Goal', 'Acceptance tests', 'Limits'):
            self.assertIn(k, t)


if __name__ == '__main__':
    unittest.main()
