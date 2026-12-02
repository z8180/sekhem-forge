#!/usr/bin/env python3
"""Continuous-improvement loop (stdlib). Runs inside Actions on a schedule.
1. Collect proposals (small, mechanical patches) on their own branches.
2. Run the same gates CI runs (tests, queue check, audit) on the branch.
3. Classify the diff: LOW risk (docs, reports, tests, sentinel/) can merge itself when all gates pass.
   Anything touching workflows, app/, film/, or any file outside the LOW list needs Zizo's approval: the PR stays open
   and an alert is written for the app.
4. Every merge is logged in CHANGELOG.md with the commit to revert (see rollback workflow).
Needs GH_TOKEN (the job token) and the gh CLI."""
import datetime, json, os, re, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOW_PREFIXES = ('docs/reports/', 'CHANGELOG.md', 'proposals/', 'intel/cases.json', 'intel/cycles/', 'intel/LEARNED.md',
                'intel/POSTURE.md', 'intel/posture.jsonl')
DRY = '--dry-run' in sys.argv


def sh(*a, check=True, **k):
    r = subprocess.run(a, cwd=ROOT, capture_output=True, text=True, **k)
    if check and r.returncode:
        raise RuntimeError(f'{a}: {r.stdout}{r.stderr}')
    return r


def gates():
    cmds = [
        [sys.executable, '-m', 'unittest', 'discover', '-s', 'sentinel', '-p', 'test_*.py'],
        [sys.executable, '-m', 'unittest', 'discover', '-s', 'tools', '-p', 'test_*.py'],
        [sys.executable, 'tools/queuecheck.py'],
        [sys.executable, 'sentinel/audit.py'],
    ]
    res = []
    for c in cmds:
        r = sh(*c, check=False)
        res.append((' '.join(c[1:4]), r.returncode == 0))
    return res


def risk(files):
    return 'LOW' if files and all(f.startswith(LOW_PREFIXES) for f in files) else 'NEEDS-APPROVAL'


# ---- proposal generators: each returns (branch, title, body, {path: new_content}) or None
def p_report():
    out = sh(sys.executable, 'sentinel/audit.py', check=False).stdout
    day = datetime.date.today().isoformat()
    body = f'# Audit report {day}\n\n```\n' + '\n'.join(out.splitlines()[-60:]) + '\n```\n'
    return (f'improve/report-{day}', f'Audit report {day}', 'Weekly defensive audit summary. Docs only.', {f'docs/reports/audit-{day}.md': body})


def _intel():
    sh(sys.executable, 'sentinel/intel.py', check=False)
    ch = {}
    for line in sh('git', 'status', '--porcelain', '--', 'intel', check=False).stdout.splitlines():
        p = line[3:].strip()
        if p.endswith('/'):
            for r, _, fs in os.walk(os.path.join(ROOT, p)):
                for f in fs:
                    q = os.path.relpath(os.path.join(r, f), ROOT)
                    ch[q] = open(os.path.join(ROOT, q)).read()
        else:
            ch[p] = open(os.path.join(ROOT, p)).read()
    return ch


def p_intel():
    day = datetime.date.today().isoformat()
    ch = _intel()
    low = {k: v for k, v in ch.items() if k != 'intel/pending.json'}
    return (f'improve/intel-{day}', f'Threat-intel cycle {day}', 'New regression cases from public advisories mapped to our assets.', low) if low else None


def p_intel_pending():
    p = os.path.join(ROOT, 'intel/pending.json')
    if not os.path.exists(p) or not json.load(open(p)):
        return None
    n = len(json.load(open(p)))
    return ('improve/intel-findings', f'Intel finding needs your decision ({n} open)', 'A newly published issue class matches code in this repo. Review intel/pending.json.', {'intel/pending.json': open(p).read()})


def p_workflow_permissions():
    changes = {}
    for f in sorted(os.listdir(os.path.join(ROOT, '.github/workflows'))):
        p = f'.github/workflows/{f}'
        t = open(os.path.join(ROOT, p)).read()
        if not re.search(r'(?m)^permissions:', t) and not re.search(r'git push|gh release|gh pr|contents: write', t):
            changes[p] = re.sub(r'(?m)^(jobs:)', 'permissions:\n  contents: read\n\\1', t, count=1)
    if not changes:
        return None
    return ('improve/workflow-permissions', 'Least-privilege token for workflows that do not write', 'Adds `permissions: contents: read` to workflows that never push or release. Touches workflows, so it needs approval.', changes)


BOT = ['-c', 'user.name=github-actions[bot]', '-c', 'user.email=41898282+github-actions[bot]@users.noreply.github.com']


def commit(msg):
    sh('git', 'add', '-A')
    sh('git', *BOT, 'commit', '-q', '-m', msg)


def revert(paths):
    for p in paths:
        if sh('git', 'ls-files', '--error-unmatch', p, check=False).returncode == 0:
            sh('git', 'checkout', '--', p)
        elif os.path.exists(os.path.join(ROOT, p)):
            os.remove(os.path.join(ROOT, p))


def main():
    """LOW-risk + green gates: commit straight to main and log in CHANGELOG.
    Anything else: the diff is saved as proposals/<name>.patch (the job token cannot edit workflows, by GitHub design),
    an alert is written for the app, and nothing changes until Zizo approves."""
    summary = []
    for g in (p_report, p_intel, p_intel_pending, p_workflow_permissions):
        prop = g()
        if not prop:
            continue
        branch, title, body, changes = prop
        name = re.sub(r'[^a-z0-9]+', '-', branch.lower()).strip('-')
        for p, c in changes.items():
            os.makedirs(os.path.dirname(os.path.join(ROOT, p)), exist_ok=True)
            open(os.path.join(ROOT, p), 'w').write(c)
        level = risk(list(changes))
        results = gates()
        green = all(ok for _, ok in results)
        line = f'{title}: risk={level} gates={"green" if green else "RED"}'
        print(line)
        summary.append(line)
        if DRY:
            revert(list(changes))
            continue
        if level == 'LOW' and green:
            commit(f'{title} (auto-merged by improvement loop)')
            sha = sh('git', 'rev-parse', 'HEAD').stdout.strip()
            ts = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M')
            with open(os.path.join(ROOT, 'CHANGELOG.md'), 'a') as f:
                f.write(f'- {ts} UTC auto-merged: {title}. Roll back: rollback workflow with commit {sha[:10]}.\n')
            commit('changelog')
        else:
            patch = sh('git', 'diff', 'HEAD').stdout
            revert(list(changes))
            os.makedirs(os.path.join(ROOT, 'proposals'), exist_ok=True)
            open(os.path.join(ROOT, f'proposals/{name}.patch'), 'w').write(patch)
            data = json.load(open(os.path.join(ROOT, 'sentinel/ALERTS.json')))
            data['alerts'].insert(0, {'id': 'prop-' + name[:30], 'ts': int(time.time()), 'level': 'warn', 'msg': f'اقتراح تحسين محتاج موافقتك: {title}'})
            json.dump(data, open(os.path.join(ROOT, 'sentinel/ALERTS.json'), 'w'), indent=1)
            commit(f'proposal awaiting approval: {title}')
    if not DRY and summary:
        for _ in range(3):
            if sh('git', 'push', '-q', 'origin', 'HEAD:main', check=False).returncode == 0:
                break
            sh('git', *BOT, 'pull', '--rebase', '-q', 'origin', 'main', check=False)
    print('\n'.join(summary) or 'no proposals')


if __name__ == '__main__':
    main()
