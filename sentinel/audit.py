#!/usr/bin/env python3
"""Defensive audit of our own repo. Stdlib only. Scope: this repo and its owner's GitHub settings.
  python sentinel/audit.py [--history] [--api]      (--api reads GH_TOKEN env, read-only GET calls)
Exit 1 if any HIGH finding.
"""
import json, os, re, subprocess, sys, urllib.request, glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get('AUDIT_REPO', 'z8180/sekhem-forge')
SKIP_DIRS = {'.git', 'node_modules', 'canary'}  # canary holds deliberate decoys
SECRET_PATTERNS = {
    'github-token': r'\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{40,}\b',
    'aws-access-key': r'\bAKIA[0-9A-Z]{16}\b',
    'google-api-key': r'\bAIza[0-9A-Za-z_\-]{35}\b',
    'slack-token': r'\bxox[baprs]-[A-Za-z0-9-]{10,}\b',
    'private-key': r'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----',
    'hf-token': r'\bhf_[A-Za-z0-9]{30,}\b',
    'generic-assignment': r'(?i)\b(?:password|passwd|secret|api[_-]?key|token)\b\s*[:=]\s*["\'][^"\'\s]{12,}["\']',
}
findings = []


def add(sev, kind, where, detail=''):
    if any(f['kind'] == kind and f['where'] == where and f['detail'] == detail for f in findings):
        return
    findings.append({'sev': sev, 'kind': kind, 'where': where, 'detail': detail})


def tracked_files(root):
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            p = os.path.join(dp, f)
            if os.path.getsize(p) < 2_000_000:
                yield p


def scan_text(path, text, label=None):
    for name, rx in SECRET_PATTERNS.items():
        for m in re.finditer(rx, text):
            line = text.count('\n', 0, m.start()) + 1
            sev = 'MED' if name == 'generic-assignment' else 'HIGH'
            add(sev, 'secret:' + name, f'{label or os.path.relpath(path, ROOT)}:{line}', 'value redacted')


def secret_scan(root):
    for p in tracked_files(root):
        try:
            t = open(p, encoding='utf-8').read()
        except Exception:
            continue
        scan_text(p, t)


def history_scan(root):
    # simple, portable: scan patch text of the last 300 commits
    p = subprocess.run(['git', '-C', root, 'log', '-p', '-300', '--no-color', '--', '.', ':(exclude)canary', ':(exclude)sentinel/sword.py'], capture_output=True, text=True, errors='ignore').stdout
    seen = set()
    for name, rx in SECRET_PATTERNS.items():
        if name == 'generic-assignment':
            continue
        for m in re.finditer(rx, p):
            key = (name, m.group(0)[:12])
            if key not in seen:
                seen.add(key)
                add('HIGH', 'secret-in-history:' + name, 'git history', 'value redacted; rotate it, deleting the commit is not enough')


def workflow_audit(root):
    for p in sorted(glob.glob(os.path.join(root, '.github', 'workflows', '*.yml'))):
        t = open(p).read()
        rel = os.path.relpath(p, root)
        if not re.search(r'(?m)^permissions:', t):
            add('MED', 'workflow:no-top-level-permissions', rel, 'default token may be broader than needed; add permissions: contents: read')
        if re.search(r'permissions:\s*write-all', t):
            add('HIGH', 'workflow:write-all', rel)
        if 'pull_request_target' in t:
            add('HIGH', 'workflow:pull_request_target', rel, 'runs with secrets on untrusted PR code')
        for m in re.finditer(r'uses:\s*([\w\-./]+)@([\w.\-]+)', t):
            if not re.fullmatch(r'[0-9a-f]{40}', m.group(2)):
                add('LOW', 'workflow:action-not-sha-pinned', rel, f'{m.group(1)}@{m.group(2)}')
        for ln in t.splitlines():
            if re.search(r'\$\{\{\s*github\.(event\.(issue|pull_request|comment|head_commit|commits)|head_ref)', ln) and not re.match(r'\s*[A-Za-z_]+:\s*\$\{\{', ln):
                add('HIGH', 'workflow:script-injection', rel, 'untrusted event field used in a script line; pass it through env: instead')
                break
        if re.search(r'echo\s+.*\$\{\{\s*secrets\.', t):
            add('HIGH', 'workflow:echo-secret', rel)


def dependency_audit(root):
    pub = os.path.join(root, 'app', 'pubspec.yaml')
    if os.path.exists(pub):
        for m in re.finditer(r'(?m)^  ([a-z_0-9]+):\s*(\S+)\s*$', open(pub).read()):
            if m.group(2) not in ('sdk: flutter',) and re.match(r'[\^>~<]', m.group(2)):
                add('LOW', 'dep:unpinned-range', 'app/pubspec.yaml', f'{m.group(1)} {m.group(2)}')
    pj = os.path.join(root, 'package.json')
    if os.path.exists(pj):
        d = json.load(open(pj))
        for sec in ('dependencies', 'devDependencies'):
            for k, v in d.get(sec, {}).items():
                if re.match(r'[\^~><*]|latest', v):
                    add('LOW', 'dep:unpinned-range', 'package.json', f'{k} {v}')
        if not os.path.exists(os.path.join(root, 'package-lock.json')):
            add('MED', 'dep:no-lockfile', 'package.json', 'no package-lock.json, installs are not reproducible')


def api(path, token):
    req = urllib.request.Request('https://api.github.com' + path, headers={'Authorization': 'token ' + token, 'Accept': 'application/vnd.github+json'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.load(r), r.headers
    except urllib.error.HTTPError as e:
        return e.code, None, e.headers


def repo_settings(token):
    s, d, h = api(f'/repos/{REPO}', token)
    if s != 200:
        add('INFO', 'api:repo-unreadable', REPO, f'HTTP {s}')
        return
    if not d.get('private'):
        add('INFO', 'repo:public', REPO, 'everything committed here is world-readable, keep secrets out')
    sa = (d.get('security_and_analysis') or {})
    if sa.get('secret_scanning', {}).get('status') != 'enabled':
        add('MED', 'repo:secret-scanning-off', REPO, 'enable secret scanning in repo settings')
    if sa.get('secret_scanning_push_protection', {}).get('status') != 'enabled':
        add('MED', 'repo:push-protection-off', REPO, 'enable push protection')
    s, b, _ = api(f'/repos/{REPO}/branches/{d.get("default_branch","main")}/protection', token)
    if s == 404:
        add('MED', 'repo:no-branch-protection', REPO, 'default branch is unprotected (acceptable for a solo repo, but force-push is possible)')
    for ep, kind in (('keys', 'deploy-key'), ('hooks', 'webhook'), ('collaborators', 'collaborator')):
        s, l, _ = api(f'/repos/{REPO}/{ep}', token)
        if s == 200 and isinstance(l, list):
            n = len(l)
            if ep == 'collaborators':
                names = [x['login'] for x in l]
                if set(names) - {REPO.split('/')[0]}:
                    add('HIGH', 'repo:unexpected-collaborator', REPO, ','.join(names))
            elif n:
                add('MED', f'repo:{kind}s-present', REPO, f'{n} found, confirm you know each one')
    s, a, h = api('/user', token)
    scopes = (h.get('X-OAuth-Scopes') or '') if h else ''
    if scopes:
        add('INFO', 'token:scopes', 'GH token', scopes)
        if 'admin:org' in scopes or 'delete_repo' in scopes:
            add('HIGH', 'token:over-privileged', 'GH token', scopes)
    exp = h.get('github-authentication-token-expiration') if h else None
    if not exp and h is not None:
        add('MED', 'token:no-expiry', 'GH token', 'token never expires, prefer a short-lived fine-grained token')


def main():
    root = ROOT
    secret_scan(root)
    workflow_audit(root)
    dependency_audit(root)
    if '--history' in sys.argv:
        history_scan(root)
    if '--api' in sys.argv and os.environ.get('GH_TOKEN'):
        repo_settings(os.environ['GH_TOKEN'])
    order = {'HIGH': 0, 'MED': 1, 'LOW': 2, 'INFO': 3}
    findings.sort(key=lambda f: order[f['sev']])
    for f in findings:
        print(f"[{f['sev']}] {f['kind']}  {f['where']}  {f['detail']}")
    c = {k: sum(1 for f in findings if f['sev'] == k) for k in order}
    print('SUMMARY', c)
    return 1 if c['HIGH'] else 0


if __name__ == '__main__':
    sys.exit(main())
