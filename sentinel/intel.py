#!/usr/bin/env python3
"""Defensive threat-intelligence loop (stdlib, free public sources only).
Sources: CISA KEV, OSV.dev, GitHub Advisory DB, NVD. Only package names/versions of OWN assets are ever sent out.
Cycle: ingest -> map to assets in scope -> generate deterministic regression cases -> posture score -> LEARNED log.
Feed text is treated as data: only whitelisted fields in strict formats become cases, never code or commands.
Usage: intel.py [--lookback DAYS] [--dry-run]  (writes under intel/ unless --dry-run)"""
import datetime, json, os, re, subprocess, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'intel')
UA = {'User-Agent': 'sekhem-forge-intel/1', 'Accept': 'application/json'}
SKIP_SCAN = ('sentinel/intel.py', 'sentinel/test_intel.py', 'sentinel/sword.py', 'sentinel/audit.py',
             'assessor/assess.py', 'assessor/mapping.py', 'assessor/test_assess.py')
SCAN_EXT = ('.py', '.dart', '.js', '.mjs', '.yml', '.yaml', '.sh')

# CWE (issue class) -> detector over OWN source. pos = a sample that MUST match, neg = a sample that must not.
DETECTORS = {
    'CWE-78': ('os-command-injection', r'shell\s*=\s*True|os\.system\(|child_process\.exec\(',
               'subprocess.run(c, shell=True)', 'subprocess.run(["ls"])'),
    'CWE-77': ('os-command-injection', None, None, None),
    'CWE-89': ('sql-string-building', r'execute\(\s*f?["\'][^"\']*(%s|\{)[^"\']*["\']\s*(%|\.format)?',
               'cur.execute(f"select {x}")', 'cur.execute("select 1")'),
    'CWE-502': ('unsafe-deserialization', r'pickle\.loads?\(|yaml\.load\((?![^)]*SafeLoader)|marshal\.loads?\(',
                'pickle.load(f)', 'json.load(f)'),
    'CWE-295': ('tls-verification-disabled', r'verify\s*=\s*False|badCertificateCallback|CERT_NONE|rejectUnauthorized\s*:\s*false',
                'requests.get(u, verify=False)', 'requests.get(u)'),
    'CWE-327': ('weak-hash-or-cipher', r'hashlib\.(md5|sha1)\(|createHash\([\'"](md5|sha1)[\'"]\)|\bDES\b',
                'hashlib.md5(b)', 'hashlib.sha256(b)'),
    'CWE-798': ('hardcoded-credential', r'(?i)(password|passwd|secret|api_?key|token)\s*[:=]\s*["\'][A-Za-z0-9_\-/+=]{12,}["\']',
                'api_key = "abcdEFGH12345678"', 'api_key = os.environ["K"]'),
    'CWE-79': ('dom-xss-sink', r'\.innerHTML\s*=|document\.write\(|dangerouslySetInnerHTML',
               'el.innerHTML = x', 'el.textContent = x'),
    'CWE-22': ('path-traversal-join', r'(?<![\w])open\(\s*(request\.|req\.|args\b|sys\.argv)|os\.path\.join\([^)]*(request|req)\.',
               'open(request.path)', 'open("fixed.txt")'),
    'CWE-918': ('ssrf-user-url', r'(urlopen|requests\.get|http\.get)\(\s*(request\.|req\.|args\b|sys\.argv)',
                'requests.get(req.url)', 'requests.get("https://x.test")'),
    'CWE-94': ('dynamic-code-eval', r'(?<![\w.])eval\(|(?<![\w.])exec\(|new Function\(',
               'eval(x)', 'ast.literal_eval(x)'),
}
DETECTORS['CWE-77'] = DETECTORS['CWE-78']
CWE_RE = re.compile(r'^CWE-\d{1,5}$')
ID_RE = re.compile(r'^[A-Za-z0-9_.:\-]{3,40}$')
VER_RE = re.compile(r'^\d+(\.\d+){0,3}$')
KEV_PRODUCTS = ('android', 'flutter', 'dart', 'python', 'github', 'ffmpeg', 'node.js', 'chromium', 'chrome', 'openssl', 'git', 'ubuntu')


def get(url, data=None, headers=None, timeout=25):
    h = dict(UA)
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def inventory():
    """Assets in scope, derived from the repo itself (not from any feed)."""
    inv = {'pkgs': [], 'actions': [], 'runtime': []}
    pub = os.path.join(ROOT, 'app', 'pubspec.yaml')
    if os.path.exists(pub):
        for m in re.finditer(r'(?m)^  ([a-z_0-9]+):\s*(\d[\w.\-+]*)\s*$', open(pub).read()):
            inv['pkgs'].append(('Pub', m.group(1), m.group(2)))
    pj = os.path.join(ROOT, 'package.json')
    if os.path.exists(pj):
        for k, v in json.load(open(pj)).get('dependencies', {}).items():
            inv['pkgs'].append(('npm', k, re.sub(r'^[\^~]', '', v)))
    wf = os.path.join(ROOT, '.github', 'workflows')
    acts = set()
    for f in sorted(os.listdir(wf)) if os.path.isdir(wf) else []:
        for m in re.finditer(r'uses:\s*([\w.\-]+/[\w.\-]+)@', open(os.path.join(wf, f)).read()):
            acts.add(m.group(1))
    inv['actions'] = sorted(acts)
    inv['runtime'] = ['Flutter 3.24.5', 'Android (APK)', 'Python 3.12', 'ffmpeg', 'GitHub Pages']
    return inv


def recent(date_s, since):
    try:
        return datetime.datetime.fromisoformat(date_s.replace('Z', '+00:00')[:19]) >= since
    except Exception:
        return False


def ingest(inv, lookback):
    since = datetime.datetime.now() - datetime.timedelta(days=lookback)
    findings, errors = [], []
    # 1) CISA KEV
    try:
        kev = get('https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json')
        for v in kev.get('vulnerabilities', []):
            if recent(v.get('dateAdded', '') + 'T00:00:00', since):
                text = f'{v.get("vendorProject", "")} {v.get("product", "")}'.lower()
                hit = [p for p in KEV_PRODUCTS if re.search(r'(?<![\w])' + re.escape(p) + r'(?![\w])', text)]
                findings.append({'src': 'CISA-KEV', 'id': v['cveID'], 'cwes': [c for c in v.get('cwes', []) if CWE_RE.match(c)],
                                 'title': f'{v.get("vendorProject", "")} {v.get("product", "")}'.strip(), 'asset': hit and ', '.join(hit),
                                 'exploited': True, 'date': v.get('dateAdded')})
    except Exception as e:
        errors.append(f'KEV: {e}')
    # 2) OSV: exact name+version of declared deps (affected for sure)
    for eco, name, ver in inv['pkgs']:
        try:
            r = get('https://api.osv.dev/v1/query', json.dumps({'package': {'name': name, 'ecosystem': eco}, 'version': ver}).encode(),
                    {'Content-Type': 'application/json'})
            for v in r.get('vulns', []):
                fixed = ''
                for a in v.get('affected', []):
                    for rg in a.get('ranges', []):
                        for ev in rg.get('events', []):
                            if ev.get('fixed') and VER_RE.match(ev['fixed']):
                                fixed = ev['fixed']
                cw = [c for c in v.get('database_specific', {}).get('cwe_ids', []) if CWE_RE.match(c)]
                findings.append({'src': 'OSV', 'id': v['id'], 'cwes': cw, 'title': (v.get('summary') or '')[:100], 'asset': f'{eco}:{name}@{ver}',
                                 'dep': {'eco': eco, 'package': name, 'version': ver, 'fixed': fixed}, 'date': v.get('published', '')[:10]})
        except Exception as e:
            errors.append(f'OSV {name}: {e}')
    # 3) GitHub advisory DB: recent advisories in ecosystems we use
    eco_map = {'Pub': 'pub', 'npm': 'npm'}
    names = {n for _, n, _ in inv['pkgs']} | set(inv['actions'])
    for eco in sorted({eco_map[e] for e, _, _ in inv['pkgs']} | {'actions'}):
        try:
            tok = os.environ.get('GH_TOKEN')
            hd = {'Authorization': f'Bearer {tok}'} if tok else {}
            q = urllib.parse.urlencode({'ecosystem': eco, 'per_page': 50, 'sort': 'published', 'direction': 'desc'})
            for a in get(f'https://api.github.com/advisories?{q}', headers=hd):
                if not recent(a.get('published_at') or '', since):
                    continue
                pk = {(x.get('package') or {}).get('name') for x in a.get('vulnerabilities', [])}
                findings.append({'src': 'GHSA', 'id': a['ghsa_id'], 'cwes': [c['cwe_id'] for c in a.get('cwes', []) if CWE_RE.match(c.get('cwe_id', ''))],
                                 'title': (a.get('summary') or '')[:100], 'asset': ', '.join(sorted(pk & names)) or None, 'date': a['published_at'][:10]})
        except Exception as e:
            errors.append(f'GHSA {eco}: {e}')
    # 4) NVD: high/critical CVEs published recently for our runtime keywords
    end = datetime.datetime.now(datetime.timezone.utc)
    st = end - datetime.timedelta(days=min(lookback, 30))
    for kw in ('flutter', 'ffmpeg'):
        try:
            q = urllib.parse.urlencode({'keywordSearch': kw, 'pubStartDate': st.strftime('%Y-%m-%dT%H:%M:%S.000'),
                                        'pubEndDate': end.strftime('%Y-%m-%dT%H:%M:%S.000'), 'resultsPerPage': 20})
            for it in get(f'https://services.nvd.nist.gov/rest/json/cves/2.0?{q}').get('vulnerabilities', []):
                c = it['cve']
                cw = [d['value'] for w in c.get('weaknesses', []) for d in w.get('description', []) if CWE_RE.match(d.get('value', ''))]
                findings.append({'src': 'NVD', 'id': c['id'], 'cwes': cw, 'title': (c['descriptions'][0]['value'] if c.get('descriptions') else '')[:100],
                                 'asset': kw, 'date': c.get('published', '')[:10]})
            time.sleep(7)
        except Exception as e:
            errors.append(f'NVD {kw}: {e}')
    return findings, errors


def make_cases(findings, seen, today):
    """Deterministic cases from whitelisted fields. Returns (new_cases, new_ids_seen, skipped_classes)."""
    cases, classes, skipped = [], {}, set()
    for f in findings:
        if not ID_RE.match(f['id']):
            continue
        if f.get('dep') and VER_RE.match(f['dep']['version']):
            cases.append({'case': f'dep-{f["id"]}', 'kind': 'dep', 'source': f['src'], 'ref': f['id'], **f['dep'], 'added': today})
        for cw in f.get('cwes', []):
            if cw in DETECTORS:
                canon = next(k for k, d in DETECTORS.items() if d[0] == DETECTORS[cw][0])
                classes.setdefault(canon, []).append(f['id'])
            else:
                skipped.add(cw)
    for cw, refs in sorted(classes.items()):
        cases.append({'case': f'class-{cw}', 'kind': 'class', 'cwe': cw, 'detector': DETECTORS[cw][0], 'ref': sorted(set(refs))[:5], 'added': today})
    have = {c['case'] for c in seen['cases']}
    return [c for c in cases if c['case'] not in have], sorted(skipped - {s for s in skipped if s in DETECTORS})


def scan_class(cwe):
    rx = re.compile(DETECTORS[cwe][1])
    hits = []
    tracked = subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True).stdout.split()
    for p in tracked:
        if p in SKIP_SCAN or not p.endswith(SCAN_EXT) or p.startswith(('docs/', 'intel/', 'proposals/')):
            continue
        try:
            for i, line in enumerate(open(os.path.join(ROOT, p), errors='ignore'), 1):
                if rx.search(line):
                    hits.append(f'{p}:{i}')
        except OSError:
            pass
    return hits


def current_version(c):
    if c['eco'] == 'Pub':
        with open(os.path.join(ROOT, 'app', 'pubspec.yaml')) as fh:
            t = fh.read()
        m = re.search(r'(?m)^  ' + re.escape(c['package']) + r':\s*(\d[\w.\-+]*)\s*$', t)
    else:
        with open(os.path.join(ROOT, 'package.json')) as fh:
            t = fh.read()
        m = re.search(r'"' + re.escape(c['package']) + r'"\s*:\s*"[\^~]?(\d[\w.\-+]*)"', t)
    return m.group(1) if m else None


def vt(v):
    return tuple(int(x) for x in re.findall(r'\d+', v)[:4])


def dep_ok(c):
    cur = current_version(c)
    if cur is None:
        return True  # dependency removed
    if c.get('fixed'):
        return vt(cur) >= vt(c['fixed'])
    return cur != c['version']


def case_fails(c):
    return (c['kind'] == 'dep' and not dep_ok(c)) or (c['kind'] == 'class' and bool(scan_class(c['cwe'])))


def posture(cases):
    r = subprocess.run([sys.executable, 'sentinel/audit.py'], cwd=ROOT, capture_output=True, text=True).stdout
    m = re.search(r'SUMMARY (\{.*\})', r)
    cnt = eval_counts(m.group(1)) if m else {'HIGH': 0, 'MED': 0, 'LOW': 0}
    bad = [c['case'] for c in cases if (c['kind'] == 'dep' and not dep_ok(c)) or (c['kind'] == 'class' and scan_class(c['cwe']))]
    score = max(0, round(100 - 20 * cnt['HIGH'] - 4 * cnt['MED'] - 0.25 * cnt['LOW'] - 15 * len(bad), 1))
    return score, cnt, bad


def eval_counts(s):
    return {k: int(v) for k, v in re.findall(r"'(\w+)': (\d+)", s)}


def trend(rows):
    out = ['# Posture score trend', '', 'Score = 100 - 20 per HIGH - 4 per MED - 0.25 per LOW - 15 per failing intel case. It measures hygiene found by our own checks, not safety.', '',
           '| date | score | HIGH | MED | LOW | failing cases | |', '|---|---|---|---|---|---|---|']
    for r in rows[-12:]:
        out.append(f'| {r["date"]} | {r["score"]} | {r["HIGH"]} | {r["MED"]} | {r["LOW"]} | {len(r["failing"])} | {"#" * int(r["score"] // 5)} |')
    if len(rows) > 1:
        d = rows[-1]['score'] - rows[-2]['score']
        out += ['', f'Change since previous run: {d:+.1f}']
    return '\n'.join(out) + '\n'


def load(name, default):
    p = os.path.join(OUT, name)
    return json.load(open(p)) if os.path.exists(p) else default


def main():
    lb = int(sys.argv[sys.argv.index('--lookback') + 1]) if '--lookback' in sys.argv else 30
    dry = '--dry-run' in sys.argv
    today = datetime.date.today().isoformat()
    inv = inventory()
    findings, errors = ingest(inv, lb)
    seen = {'cases': load('cases.json', [])}
    new, unmapped = make_cases(findings, seen, today)
    pend0 = load('pending.json', [])
    # a case that already fails on our own code is NOT merged as a test: it is held as a finding for Zizo's decision
    held, ok = {}, []
    for c in pend0 + [x for x in new if x['case'] not in {p['case'] for p in pend0}]:
        (held.setdefault(c['case'], c) if case_fails(c) else ok.append(c))
    new = ok
    cases = seen['cases'] + new
    score, cnt, bad = posture(cases + list(held.values()))
    rel = [f for f in findings if f.get('asset')]
    by = {}
    for f in findings:
        by[f['src']] = by.get(f['src'], 0) + 1
    rep = [f'# Threat-intel cycle {today}', '', f'Lookback {lb} days. Assets in scope: {len(inv["pkgs"])} packages, {len(inv["actions"])} GitHub Actions, runtime: {", ".join(inv["runtime"])}.',
           f'Ingested: {by}. Mapped to our assets: {len(rel)}. New regression cases: {len(new)}. Posture score: {score}.', '']
    if errors:
        rep += ['Source errors (the cycle continues without them): ' + '; '.join(errors), '']
    rep += ['## Mapped to our assets', ''] + ([f'- {f["src"]} {f["id"]} ({f["asset"]}): {f["title"]}' for f in rel[:40]] or ['- none']) + ['', '## New cases', '']
    rep += [f'- {c["case"]} ({c["kind"]})' for c in new] or ['- none']
    rep += ['', '## Held findings (own code matches a newly published issue class; needs Zizo decision)', ''] + (
        [f'- {c["case"]}: ' + ', '.join(scan_class(c['cwe'])[:6]) if c['kind'] == 'class' else f'- {c["case"]}: {c["package"]}@{c["version"]}' for c in held.values()] or ['- none'])
    rep += ['', f'Issue classes seen with no detector yet (candidates for the next detector): {", ".join(unmapped[:15]) or "none"}', '',
            'Failing cases need action (a failing case blocks auto-merge and goes to Zizo): ' + (', '.join(bad) or 'none')]
    rows = [json.loads(x) for x in open(os.path.join(OUT, 'posture.jsonl'))] if os.path.exists(os.path.join(OUT, 'posture.jsonl')) else []
    rows = [r for r in rows if r['date'] != today] + [{'date': today, 'score': score, **cnt, 'failing': bad}]
    learned = f'- {today}: ingested {sum(by.values())} items from {len(by)} sources, {len(rel)} touch our assets, learned {len(new)} new case(s): ' + (', '.join(c['case'] for c in new) or 'none') + f'; held for decision: {len(held)}.\n'
    print('\n'.join(rep))
    if dry:
        return
    os.makedirs(os.path.join(OUT, 'cycles'), exist_ok=True)
    json.dump(cases, open(os.path.join(OUT, 'cases.json'), 'w'), indent=1)
    if held or pend0:
        json.dump(list(held.values()), open(os.path.join(OUT, 'pending.json'), 'w'), indent=1)
    open(os.path.join(OUT, 'cycles', f'{today}.md'), 'w').write('\n'.join(rep) + '\n')
    open(os.path.join(OUT, 'posture.jsonl'), 'w').write(''.join(json.dumps(r) + '\n' for r in rows))
    open(os.path.join(OUT, 'POSTURE.md'), 'w').write(trend(rows))
    lp = os.path.join(OUT, 'LEARNED.md')
    old = open(lp).read() if os.path.exists(lp) else '# What the system learned\n\n'
    if learned not in old:
        open(lp, 'w').write(old + learned)


if __name__ == '__main__':
    main()
