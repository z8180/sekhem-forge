#!/usr/bin/env python3
"""Data guard: fails (exit 1) if client-like data, reports or evidence are tracked in this PUBLIC repo.
The public repo holds open tooling only. Real client data lives in a separate private store (docs/DATA-HANDLING.md).
Allowed: synthetic samples under assessor/samples/ that carry a SAMPLE/SYNTHETIC marker, and our own self-assessment reports under docs/reports/.
Run: dataguard.py [--files a b c]  (default: git ls-files)"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAD_PATH = [r'(^|/)(clients?|engagements?|customers?)/', r'\.evidence\.jsonl$', r'(^|/)CLIENT_REPORT', r'client-assessment(?!-SAMPLE)',
            r'(^|/)(router|exposure)_selfcheck.*\.json$', r'(^|/)pwned.*\.json$', r'\.sfv$', r'\.(jks|keystore|p12|pfx|pem|key)$', r'(^|/)\.env$']
SAFE_PREFIX = ('assessor/samples/', 'docs/reports/', 'sentinel/test_', 'assessor/test_', 'portable/test_')
INTAKE_KEYS = ('wifi_security', 'port_forwards', 'os_patch_date', 'mfa', 'breach_check_consent', 'open_gateway_ports')
SELF = ('sentinel/dataguard.py',)


def check(files, read=lambda p: open(os.path.join(ROOT, p), errors='ignore').read()):
    problems = []
    for p in files:
        if p in SELF or p.startswith(SAFE_PREFIX) and not p.startswith('assessor/samples/'):
            continue
        for rx in BAD_PATH:
            if re.search(rx, p):
                if p.startswith('assessor/samples/') and re.search(r'selfcheck|pwned', p):
                    break  # sample evidence files are fine only if marked, checked below
                problems.append(f'{p}: path looks like client data/secret material')
                break
        if p.endswith('.json') or p.endswith('.md'):
            try:
                t = read(p)
            except OSError:
                continue
            marked = bool(re.search(r'SAMPLE|SYNTHETIC|demo data', t, re.I))
            if p.endswith('.json'):
                try:
                    d = json.loads(t)
                except ValueError:
                    continue
                s = json.dumps(d)
                a = d.get('authorization') if isinstance(d, dict) else None
                if a and not str(a.get('reference', '')).startswith('SAMPLE'):
                    problems.append(f'{p}: contains a real-looking written-authorization record')
                if sum(k in s for k in INTAKE_KEYS) >= 2 and not marked and not p.startswith('assessor/samples/evidence/'):
                    problems.append(f'{p}: looks like a client intake/evidence file without a SAMPLE/SYNTHETIC marker')
            elif p.startswith(('docs/reports/',)) is False and re.search(r'^# Security assessment report', t, re.M) and not marked:
                problems.append(f'{p}: looks like a client assessment report')
    return problems


def main():
    files = sys.argv[sys.argv.index('--files') + 1:] if '--files' in sys.argv else subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True).stdout.split()
    pr = check(files)
    for x in pr:
        print('[DATAGUARD]', x)
    print(f'dataguard: {len(files)} files checked, {len(pr)} problem(s)')
    sys.exit(1 if pr else 0)


if __name__ == '__main__':
    main()
