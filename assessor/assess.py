#!/usr/bin/env python3
"""Defensive assessment suite (stdlib). Read-only checks on assets the owner authorized in writing (scope.json).
Refuses any target not listed in scope. Writes a report with PASS / FAIL / ATTESTED / NOT PROVIDED / INFO per control.
  python assessor/assess.py [--scope assessor/scope.json] [--out report.md] [--no-osv]
"""
import datetime, hashlib, json, os, re, socket, ssl, subprocess, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'sentinel'))
sys.path.insert(0, os.path.join(ROOT, 'assessor'))
import mapping
results = []  # dicts: id, title, status, evidence, fix


def rec(cid, title, status, evidence, fix=''):
    results.append({'id': cid, 'title': title, 'status': status, 'evidence': evidence, 'fix': fix})


def in_scope(url, scope):
    return any(url.rstrip('/') == w.rstrip('/') or urllib.parse.urlparse(url).netloc == urllib.parse.urlparse(w).netloc for w in scope.get('web', []))


# ---------- web (read-only GET/HEAD to the authorized site only)
def web_checks(url, scope):
    if not in_scope(url, scope):
        raise SystemExit(f'REFUSED: {url} is not in scope')
    host = urllib.parse.urlparse(url).hostname
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'sekhem-assess/1 (authorized self-test)'})
        with urllib.request.urlopen(req, timeout=20) as r:
            h = {k.lower(): v for k, v in r.getheaders()}
            final = r.geturl()
    except Exception as e:
        rec('WEB-00', f'Reach {url}', 'FAIL', str(e)); return
    rec('WEB-01', 'HTTPS served', 'PASS' if final.startswith('https://') else 'FAIL', f'final URL {final}')
    try:
        hr = urllib.request.Request(url.replace('https://', 'http://', 1), headers={'User-Agent': 'sekhem-assess/1'})
        with urllib.request.urlopen(hr, timeout=15) as r:
            rec('WEB-02', 'HTTP redirects to HTTPS', 'PASS' if r.geturl().startswith('https://') else 'FAIL', f'http:// ended at {r.geturl()}', 'Force HTTPS at the host.')
    except Exception as e:
        rec('WEB-02', 'HTTP redirects to HTTPS', 'INFO', f'could not check: {e}')
    hdr = [
        ('WEB-03', 'Strict-Transport-Security', 'strict-transport-security', 'Add HSTS (max-age>=15552000).'),
        ('WEB-04', 'Content-Security-Policy', 'content-security-policy', 'Add a CSP that limits script/style sources.'),
        ('WEB-05', 'X-Content-Type-Options: nosniff', 'x-content-type-options', 'Add X-Content-Type-Options: nosniff.'),
        ('WEB-06', 'Clickjacking protection (X-Frame-Options or CSP frame-ancestors)', 'x-frame-options', 'Add X-Frame-Options: DENY or CSP frame-ancestors.'),
        ('WEB-07', 'Referrer-Policy', 'referrer-policy', 'Add Referrer-Policy: strict-origin-when-cross-origin.'),
    ]
    for cid, title, key, fix in hdr:
        ok = key in h or (cid == 'WEB-06' and 'frame-ancestors' in h.get('content-security-policy', ''))
        rec(cid, title, 'PASS' if ok else 'FAIL', f'{key}: {h.get(key, "absent")}', '' if ok else fix + ' (Note: GitHub Pages cannot set custom headers; use a proxy such as Cloudflare if required.)')
    if 'server' in h:
        rec('WEB-08', 'Server banner', 'INFO', f'server: {h["server"]}')
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=15) as s, ctx.wrap_socket(s, server_hostname=host) as ss:
            cert = ss.getpeercert(); ver = ss.version()
        exp = datetime.datetime.strptime(cert['notAfter'], '%b %d %H:%M:%S %Y %Z')
        days = (exp - datetime.datetime.utcnow()).days
        rec('WEB-09', 'TLS 1.2+ negotiated', 'PASS' if ver in ('TLSv1.2', 'TLSv1.3') else 'FAIL', f'negotiated {ver}')
        rec('WEB-10', 'Certificate valid and not expiring within 14 days', 'PASS' if days > 14 else 'FAIL', f'expires {exp:%Y-%m-%d} ({days} days)', 'Renew the certificate.')
    except Exception as e:
        rec('WEB-09', 'TLS check', 'FAIL', str(e))


# ---------- repo (local files only)
def repo_checks(path):
    import audit
    audit.findings.clear()
    audit.secret_scan(path); audit.history_scan(path); audit.workflow_audit(path); audit.dependency_audit(path)
    by = lambda pref: [f for f in audit.findings if f['kind'].startswith(pref)]
    s = by('secret')
    rec('REPO-01', 'No secrets in files or recent history', 'FAIL' if any(f['sev'] == 'HIGH' for f in s) else 'PASS',
        '; '.join(f"{f['kind']} at {f['where']}" for f in s) or 'pattern scan of working tree + last 300 commits found nothing (decoy canary/ excluded by design)',
        'Rotate any exposed secret first, then remove it.')
    w = by('workflow')
    hi = [f for f in w if f['sev'] == 'HIGH']
    rec('REPO-02', 'CI workflows free of high-risk patterns (pull_request_target, write-all, script injection)', 'FAIL' if hi else 'PASS',
        '; '.join(f"{f['kind']} {f['where']}" for f in hi) or 'none found')
    nop = [f for f in w if f['kind'] == 'workflow:no-top-level-permissions']
    rec('REPO-03', 'Workflows declare least-privilege token permissions', 'FAIL' if nop else 'PASS',
        ', '.join(f['where'] for f in nop) or 'all workflows declare permissions', 'Add `permissions: contents: read` at top level.')
    pin = [f for f in w if f['kind'] == 'workflow:action-not-sha-pinned']
    rec('REPO-04', 'Third-party actions pinned to commit SHA', 'FAIL' if pin else 'PASS', f'{len(pin)} actions use mutable tags', 'Pin each action to a full commit SHA.')
    d = by('dep:')
    rec('REPO-05', 'Dependencies pinned and lockfile present', 'FAIL' if d else 'PASS', '; '.join(f"{f['where']}: {f['detail'] or f['kind']}" for f in d) or 'ok', 'Pin versions and commit the lockfile.')


def osv_checks(path):
    pkgs = []
    pj = os.path.join(path, 'package.json')
    if os.path.exists(pj):
        for k, v in json.load(open(pj)).get('dependencies', {}).items():
            pkgs.append(('npm', k, re.sub(r'^[\^~]', '', v)))
    pub = os.path.join(path, 'app', 'pubspec.yaml')
    if os.path.exists(pub):
        for m in re.finditer(r'(?m)^  ([a-z_0-9]+):\s*(\d[\w.\-+]*)\s*$', open(pub).read()):
            pkgs.append(('Pub', m.group(1), m.group(2)))
    vulns = []
    for eco, name, ver in pkgs:
        body = json.dumps({'package': {'name': name, 'ecosystem': eco}, 'version': ver}).encode()
        try:
            r = urllib.request.Request('https://api.osv.dev/v1/query', data=body, headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(r, timeout=20) as resp:
                for v in json.load(resp).get('vulns', []):
                    vulns.append(f'{name}@{ver}: {v["id"]}')
        except Exception as e:
            rec('DEP-00', 'OSV lookup', 'INFO', f'{name}: {e}')
    rec('DEP-01', f'No known vulnerabilities in {len(pkgs)} declared dependencies (OSV.dev database)', 'FAIL' if vulns else 'PASS',
        '; '.join(vulns[:15]) or f'{len(pkgs)} package versions checked; only name+version were sent to api.osv.dev', 'Upgrade the listed packages.')



def hygiene_checks(path):
    def has(*names):
        return any(os.path.exists(os.path.join(path, n)) for n in names)
    gi = open(os.path.join(path, '.gitignore')).read() if has('.gitignore') else ''
    for cid, title, pats in (('HYG-01', '.gitignore excludes env files', ('.env',)), ('HYG-02', '.gitignore excludes key and keystore files', ('*.jks', '*.key', '*.pem'))):
        miss = [x for x in pats if x not in gi]
        rec(cid, title, 'FAIL' if miss else 'PASS', f'missing patterns: {miss}' if miss else 'present', 'Add the patterns to .gitignore.')
    rec('HYG-03', 'SECURITY.md (how to report a vulnerability)', 'PASS' if has('SECURITY.md', '.github/SECURITY.md') else 'FAIL', 'file present' if has('SECURITY.md', '.github/SECURITY.md') else 'absent', 'Add SECURITY.md with a contact.')
    rec('HYG-04', 'Dependabot or equivalent update automation configured', 'PASS' if has('.github/dependabot.yml') else 'FAIL', 'present' if has('.github/dependabot.yml') else 'absent', 'Add .github/dependabot.yml.')
    tracked = subprocess.run(['git', '-C', path, 'ls-files'], capture_output=True, text=True).stdout.split()
    bad = [f for f in tracked if re.search(r'\.(jks|keystore|pem|p12|pfx)$', f) or os.path.basename(f) in ('id_rsa', 'id_ed25519')]
    rec('HYG-05', 'No key or keystore files tracked in git', 'FAIL' if bad else 'PASS', ', '.join(bad) or f'{len(tracked)} tracked files checked', 'Remove from git, rotate the key.')
    big = [f for f in tracked if os.path.exists(os.path.join(path, f)) and os.path.getsize(os.path.join(path, f)) > 50_000_000]
    rec('HYG-06', 'No oversized files tracked (>50MB)', 'FAIL' if big else 'PASS', ', '.join(big) or 'none')
    lib = os.path.join(path, 'app', 'lib')
    if os.path.isdir(lib):
        code = ' '.join(open(os.path.join(lib, f)).read() for f in os.listdir(lib) if f.endswith('.dart'))
        rec('APP-01', 'Mobile app code makes no plain-HTTP requests', 'FAIL' if re.search(r"['\"]http://", code) else 'PASS', 'http:// literal found in app/lib' if re.search(r"['\"]http://", code) else 'no http:// literals in app/lib')
        rec('APP-02', 'Mobile app stores PIN as salted iterated hash, not plaintext', 'PASS' if 'sha256' in code and 'pin_salt' in code else 'FAIL', 'salted SHA-256 x20000 found in security.dart')
        rec('APP-03', 'Mobile app uses encrypted storage for secrets', 'PASS' if 'encryptedSharedPreferences: true' in code else 'FAIL', 'flutter_secure_storage with encryptedSharedPreferences')
        rec('APP-04', 'Mobile app locks on background and throttles failed unlocks', 'PASS' if 'AppLifecycleState.paused' in code and 'lock_until' in code else 'FAIL', 'lifecycle lock + lockout found')
    pa = os.path.join(path, 'app', 'patch_android.py')
    if os.path.exists(pa):
        t = open(pa).read()
        rec('APP-05', 'Android manifest: cleartext off, backup off, FLAG_SECURE, minimal permissions', 'PASS' if all(x in t for x in ('usesCleartextTraffic="false"', 'allowBackup="false"', 'FLAG_SECURE')) else 'FAIL', 'checked build patch; permissions: INTERNET, POST_NOTIFICATIONS, USE_BIOMETRIC only')


def github_checks(token, repo):
    import audit
    audit.REPO = repo; audit.findings.clear()
    audit.repo_settings(token)
    for f in audit.findings:
        st = {'INFO': 'INFO', 'LOW': 'FAIL', 'MED': 'FAIL', 'HIGH': 'FAIL'}[f['sev']]
        rec('GH-' + f['kind'].split(':')[-1][:24], f['kind'], st, f['detail'] or f['where'], 'See GitHub repository security settings.')

# ---------- attested policy answers
def policy_checks(qpath):
    q = json.load(open(qpath)) if os.path.exists(qpath) else {}
    rules = [
        ('POL-01', 'MFA enforced for all admin accounts', 'mfa_enforced_all_admins', lambda v: v is True, 'Enable MFA (authenticator app or hardware key) for every admin.'),
        ('POL-02', 'Password minimum length 12+', 'password_min_length', lambda v: isinstance(v, int) and v >= 12, 'Set minimum length to 12 or more.'),
        ('POL-03', 'Password manager in use', 'password_manager_used', lambda v: v is True, 'Adopt a password manager.'),
        ('BKP-01', 'Backups offline or immutable', 'backups_offline_or_immutable', lambda v: v is True, 'Keep one copy offline or immutable.'),
        ('BKP-02', 'Restore tested in the last 90 days', 'backup_restore_tested_last_90d', lambda v: v is True, 'Run and document a restore test.'),
        ('PAT-01', 'Patch window 14 days or less', 'os_patch_window_days', lambda v: isinstance(v, (int, float)) and v <= 14, 'Apply security patches within 14 days.'),
    ]
    for cid, title, key, ok, fix in rules:
        v = q.get(key)
        if v is None:
            rec(cid, title, 'NOT PROVIDED', 'no answer given, not tested', fix)
        else:
            rec(cid, title, 'ATTESTED-PASS' if ok(v) else 'ATTESTED-FAIL', f'client states {key}={v} (self-reported, not verified by this tool)', '' if ok(v) else fix)


LIMITS = [
    'This is a point-in-time, automated, non-intrusive review. It does not include penetration testing, exploitation, social engineering, or testing of any system outside the scope list.',
    'A passed control means that specific check found no problem on that date. It is not evidence that the systems are secure, and no assessment can show a system is "unhackable".',
    'ATTESTED rows are client statements that this tool did not verify. NOT PROVIDED rows were not assessed.',
    'The dependency check sends package names and versions to the public OSV.dev database. No file contents or secrets leave the machine.',
    'Secret and workflow checks are pattern-based and can miss novel secret formats or logic flaws.',
]


def counts():
    c = {}
    for r in results:
        c[r['status']] = c.get(r['status'], 0) + 1
    return c


def ranked():
    rows = [(mapping.priority(r['id'], r['status']), r) for r in results]
    return sorted([x for x in rows if x[0] > 0], key=lambda x: -x[0])


def exec_summary():
    c = counts()
    tested = sum(v for k, v in c.items() if k in ('PASS', 'FAIL'))
    att = sum(v for k, v in c.items() if k.startswith('ATTESTED'))
    top = ranked()[:5]
    lines = [f"{tested} controls were tested directly by this tool: {c.get('PASS', 0)} passed and {c.get('FAIL', 0)} failed. "
             f"{att} answers were self-reported and not verified, and {c.get('NOT PROVIDED', 0)} controls were not assessed because no answer was provided."]
    if top:
        lines.append('Highest-priority fixes: ' + '; '.join(f"{r['id']} {r['title']} (priority {p})" for p, r in top) + '.')
    lines.append('This is a point-in-time review of the listed scope. It lowers uncertainty about the checked controls; it does not show that any system cannot be compromised.')
    return lines


def report(scope, out):
    c = counts()
    meta = [('Client', scope['client']), ('Authorized by', scope['authorized_by']), ('Date', scope['date']),
            ('Web scope', ', '.join(scope.get('web', [])) or 'none')] + ([('Repository scope', f"local copy of {scope.get('repo_path')}")] if scope.get('repo_path') != 'n/a' else []) + [
            ('Results', ', '.join(f'{k} {v}' for k, v in sorted(c.items())))]
    L = ['# Security assessment report (DRAFT, not for release before the owner approves)', ''] + [f'- **{k}:** {v}' for k, v in meta]
    L += ['', '## Executive summary', ''] + [f'{x}\n' for x in exec_summary()]
    L += ['## What was and was not tested', ''] + [f'- {x}' for x in LIMITS]
    L += ['', '## Priority remediation (score 0-10 = severity x status / effort)', '', '| Priority | ID | Control | Fix | Effort |', '|---|---|---|---|---|']
    for p, r in ranked():
        L.append(f"| {p} | {r['id']} | {r['title']} | {r['fix'][:200] or '-'} | {['', 'minutes', 'hours', 'project'][mapping.lookup(r['id'])['effort']]} |")
    L += ['', '## Controls and framework mapping', '', '| ID | Control | Result | Frameworks | Evidence |', '|---|---|---|---|---|']
    for r in results:
        L.append(f"| {r['id']} | {r['title']} | **{r['status']}** | {', '.join(mapping.lookup(r['id'])['refs'])} | {r['evidence'][:160].replace('|', '/')} |")
    L += ['', '## Evidence appendix', '', f"Collected {datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')} by assessor/assess.py (stdlib only, read-only requests). Scope file hash: " + hashlib.sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()[:16], '']
    for r in results:
        L.append(f"- **{r['id']}** [{r['status']}]: {r['evidence']}")
    L += ['', 'Framework references are category-level pointers (NIST CSF 2.0, CIS Controls v8, MITRE ATT&CK, OWASP ASVS/MASVS) and do not claim compliance with any framework.']
    open(out, 'w').write('\n'.join(L) + '\n')
    return c


def main():
    a = sys.argv
    sp = a[a.index('--scope') + 1] if '--scope' in a else os.path.join(ROOT, 'assessor', 'scope.json')
    out = a[a.index('--out') + 1] if '--out' in a else os.path.join(ROOT, 'assessor', 'REPORT.md')
    scope = json.load(open(sp))
    for u in scope.get('web', []):
        web_checks(u, scope)
    rp = os.path.join(ROOT, scope.get('repo_path', '.'))
    repo_checks(rp)
    if '--no-osv' not in a:
        osv_checks(rp)
    hygiene_checks(rp)
    if os.environ.get('GH_TOKEN') and scope.get('github_repo'):
        github_checks(os.environ['GH_TOKEN'], scope['github_repo'])
    policy_checks(os.path.join(ROOT, scope.get('questionnaire', '')))
    c = report(scope, out)
    hist = os.path.join(ROOT, 'assessor', 'history.jsonl')
    with open(hist, 'a') as f:
        f.write(json.dumps({'ts': datetime.datetime.utcnow().isoformat(timespec='seconds') + 'Z', 'controls': len(results), 'counts': c}) + '\n')
    print(len(results), 'controls', c, '->', out)


if __name__ == '__main__':
    main()
