#!/usr/bin/env python3
"""Self-score for the forge. Transparent formula, written to sentinel/SCORE.json (read by the app).
This measures our OWN checks. It is not proof of security.
Formula: 100, minus 30 per failing unit-test suite, 40 per HIGH audit finding, 4 per MED, 0.2 per LOW (max 10),
10 per MISSED sword attack. Floor 0. History keeps the last 30 changes."""
import ast, json, os, re, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'sentinel', 'SCORE.json')
SUITES = ['sentinel', 'tools', 'assessor', 'portable']


def run(cmd):
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=600)
    return p.returncode, p.stdout + p.stderr


def tests():
    total, failed = 0, 0
    for s in SUITES:
        rc, out = run([sys.executable, '-m', 'unittest', 'discover', '-s', s, '-p', 'test_*.py'])
        m = re.search(r'Ran (\d+) test', out)
        total += int(m.group(1)) if m else 0
        failed += 1 if rc else 0
    return total, failed


def summary(cmd):
    _, out = run(cmd)
    m = re.findall(r'SUMMARY (\{.*\})', out)
    return ast.literal_eval(m[-1]) if m else {}


def compute():
    total, failed = tests()
    sword = summary([sys.executable, 'sentinel/sword.py'])
    audit = summary([sys.executable, 'sentinel/audit.py'])
    score = 100.0 - 30 * failed - 40 * audit.get('HIGH', 0) - 4 * audit.get('MED', 0) - min(10, 0.2 * audit.get('LOW', 0)) - 10 * sword.get('MISSED', 0)
    return {'score': round(max(0.0, score), 1), 'tests': total, 'suites_failed': failed, 'sword': sword, 'audit': audit}


def update(cur, prev, now=None):
    now = now or time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    hist = (prev or {}).get('history', [])
    keys = ('score', 'tests', 'suites_failed', 'sword', 'audit')
    if prev and all(prev.get(k) == cur[k] for k in keys):
        return prev
    hist.append({'t': now, 'score': cur['score']})
    out = dict(cur, t=now, history=hist[-30:], note='Measures our own checks. Not proof of security.')
    return out


if __name__ == '__main__':
    prev = json.load(open(OUT)) if os.path.exists(OUT) else None
    res = update(compute(), prev)
    json.dump(res, open(OUT, 'w'), ensure_ascii=False, indent=1)
    print('SCORE', res['score'], res['tests'], 'tests')
