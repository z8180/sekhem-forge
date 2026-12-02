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
LOW_PREFIXES = ('docs/reports/', 'CHANGELOG.md', 'sentinel/test_', 'tools/test_')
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


def main():
    gens = [p_report, p_workflow_permissions]
    base = sh('git', 'rev-parse', 'HEAD').stdout.strip()
    summary = []
    for g in gens:
        prop = g()
        if not prop:
            continue
        branch, title, body, changes = prop
        sh('git', 'checkout', '-q', '-B', branch, base)
        for p, c in changes.items():
            os.makedirs(os.path.dirname(os.path.join(ROOT, p)), exist_ok=True)
            open(os.path.join(ROOT, p), 'w').write(c)
        files = list(changes)
        level = risk(files)
        results = gates()
        green = all(ok for _, ok in results)
        line = f'{title}: risk={level} gates={"green" if green else "RED"} {results}'
        print(line)
        summary.append(line)
        if DRY:
            sh('git', 'checkout', '-q', '-f', base)
            continue
        sh('git', 'add', '-A')
        sh('git', '-c', 'user.name=github-actions[bot]', '-c', 'user.email=41898282+github-actions[bot]@users.noreply.github.com', 'commit', '-q', '-m', title)
        sh('git', 'push', '-q', '-f', 'origin', branch)
        pr = sh('gh', 'pr', 'create', '--base', 'main', '--head', branch, '--title', title, '--body', f'{body}\n\nRisk: **{level}**. Gates: {"green" if green else "red"}.\n{results}', check=False)
        if pr.returncode and 'already exists' not in pr.stderr:
            print(pr.stderr)
        sh('git', 'checkout', '-q', '-f', 'main')
        if level == 'LOW' and green:
            sh('git', 'merge', '--squash', branch)
            sh('git', 'checkout', '-q', 'main')
            ts = datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M')
            sh('git', '-c', 'user.name=github-actions[bot]', '-c', 'user.email=41898282+github-actions[bot]@users.noreply.github.com', 'commit', '-q', '-m', f'{title} (auto-merged by improvement loop)')
            sha = sh('git', 'rev-parse', 'HEAD').stdout.strip()
            with open(os.path.join(ROOT, 'CHANGELOG.md'), 'a') as f:
                f.write(f'- {ts} UTC auto-merged: {title}. Roll back with `git revert {sha[:10]}` or the rollback workflow.\n')
            sh('git', 'add', 'CHANGELOG.md')
            sh('git', '-c', 'user.name=github-actions[bot]', '-c', 'user.email=41898282+github-actions[bot]@users.noreply.github.com', 'commit', '-q', '-m', 'changelog')
            sh('gh', 'pr', 'close', branch, '--comment', f'Merged by the loop as {sha[:10]}.', check=False)
            base = sh('git', 'rev-parse', 'HEAD').stdout.strip()
        else:
            data = json.load(open(os.path.join(ROOT, 'sentinel/ALERTS.json')))
            data['alerts'].insert(0, {'id': 'pr-' + re.sub(r'\W', '', branch)[:14] + str(int(time.time()) // 86400), 'ts': int(time.time()), 'level': 'warn', 'msg': f'اقتراح محتاج موافقتك: {title}'})
            json.dump(data, open(os.path.join(ROOT, 'sentinel/ALERTS.json'), 'w'), indent=1)
            sh('git', 'add', 'sentinel/ALERTS.json')
            sh('git', '-c', 'user.name=github-actions[bot]', '-c', 'user.email=41898282+github-actions[bot]@users.noreply.github.com', 'commit', '-q', '-m', 'alert: proposal needs approval')
            base = sh('git', 'rev-parse', 'HEAD').stdout.strip()
    if not DRY:
        sh('git', 'push', '-q', 'origin', 'main')
    print('\n'.join(summary) or 'no proposals')


if __name__ == '__main__':
    main()
