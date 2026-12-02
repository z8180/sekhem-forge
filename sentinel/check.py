#!/usr/bin/env python3
"""Integrity sentinel for our own repo. Stdlib only.
Compares canary files and .github/workflows against sentinel/baseline.json,
checks who pushed, and appends new findings to sentinel/ALERTS.json.
  python sentinel/check.py            check, write alerts, exit 1 on crit
  python sentinel/check.py --rebaseline   accept the current state (do this after a legit change)
"""
import hashlib, json, os, sys, glob, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, 'sentinel', 'baseline.json')
ALERTS = os.path.join(ROOT, 'sentinel', 'ALERTS.json')
TRUSTED = {'z8180', 'github-actions[bot]'}


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def snapshot():
    snap = {'canary': {}, 'workflows': {}}
    cd = os.path.join(ROOT, 'canary')
    for n in sorted(os.listdir(cd) if os.path.isdir(cd) else []):
        p = os.path.join(cd, n)
        snap['canary'][os.path.relpath(p, ROOT)] = sha(p)
    for p in sorted(glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml"))):
        snap['workflows'][os.path.relpath(p, ROOT)] = sha(p)
    return snap


def diff(base, cur):
    out = []
    for kind, level in (('canary', 'crit'), ('workflows', 'warn')):
        b, c = base.get(kind, {}), cur.get(kind, {})
        for k in sorted(set(b) | set(c)):
            if k not in c:
                out.append((level, f'{k} deleted', f'{kind}:del:{k}:{b[k][:8]}'))
            elif k not in b:
                out.append((level, f'{k} is new', f'{kind}:new:{k}:{c[k][:8]}'))
            elif b[k] != c[k]:
                out.append((level, f'{k} modified', f'{kind}:mod:{k}:{c[k][:8]}'))
    return out


def main():
    cur = snapshot()
    if '--rebaseline' in sys.argv:
        json.dump(cur, open(BASE, 'w'), indent=1, sort_keys=True)
        print('baseline written:', {k: len(v) for k, v in cur.items()})
        return 0
    base = json.load(open(BASE))
    findings = diff(base, cur)
    actor = os.environ.get('GITHUB_ACTOR', '')
    if os.environ.get('GITHUB_EVENT_NAME') == 'push' and actor and actor not in TRUSTED:
        findings.append(('crit', f'push by unknown account {actor}', f'actor:{actor}:{os.environ.get("GITHUB_SHA","")[:8]}'))
    data = json.load(open(ALERTS)) if os.path.exists(ALERTS) else {'alerts': []}
    have = {a['id'] for a in data['alerts']}
    new = []
    for level, msg, key in findings:
        i = hashlib.sha256(key.encode()).hexdigest()[:12]
        if i not in have:
            a = {'id': i, 'ts': int(time.time()), 'level': level, 'msg': msg}
            data['alerts'].insert(0, a)
            new.append(a)
    data['alerts'] = data['alerts'][:50]
    json.dump(data, open(ALERTS, 'w'), indent=1)
    for f in findings:
        print(f[0].upper(), f[1])
    print(f'{len(findings)} findings, {len(new)} new alerts')
    return 1 if any(f[0] == 'crit' for f in findings) else 0


if __name__ == '__main__':
    sys.exit(main())
