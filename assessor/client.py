#!/usr/bin/env python3
"""Client assessment modules (stdlib): router/WiFi, network exposure, mobile, website, accounts.
Passive and read-only. Works only from (a) the client's intake answers, (b) JSON produced by the client-run scripts in clientkit/,
and (c) a few plain GET requests to web assets listed in the written-authorization scope. No exploitation, no scanning of anything else.
  python assessor/client.py --scope S.json --intake I.json [--evidence-dir DIR] [--out report.md]"""
import datetime, hashlib, json, os, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'assessor'))
sys.path.insert(0, os.path.join(ROOT, 'sentinel'))
import assess

rec = assess.rec
RISKY = {21: 'FTP', 23: 'Telnet', 445: 'SMB', 3389: 'RDP', 5900: 'VNC', 3306: 'MySQL', 5432: 'PostgreSQL', 6379: 'Redis',
         27017: 'MongoDB', 9200: 'Elasticsearch', 7547: 'TR-069 (ISP management)', 1900: 'UPnP', 5555: 'ADB', 8291: 'MikroTik Winbox'}
WIFI_OK = {'WPA3': 'PASS', 'WPA2/WPA3': 'PASS', 'WPA2': 'PASS'}
WIFI_BAD = {'WPA': 'FAIL', 'WEP': 'FAIL', 'OPEN': 'FAIL', 'NONE': 'FAIL'}


class ScopeError(SystemExit):
    pass


def validate_scope(sc, today=None):
    """Written client authorization is mandatory. The tool records the reference; a human must hold the signed document."""
    today = today or datetime.date.today()
    a = sc.get('authorization') or {}
    for k in ('reference', 'signed_by', 'signed_date', 'expires'):
        if not str(a.get(k, '')).strip() or 'REPLACE' in str(a.get(k)).upper():
            raise ScopeError(f'REFUSED: written authorization missing or placeholder ({k})')
    if datetime.date.fromisoformat(a['expires']) < today:
        raise ScopeError('REFUSED: authorization expired ' + a['expires'])
    if datetime.date.fromisoformat(a['signed_date']) > today:
        raise ScopeError('REFUSED: authorization date is in the future')
    if not (sc.get('web') or sc.get('routers') or sc.get('networks') or sc.get('mobiles') or sc.get('accounts')):
        raise ScopeError('REFUSED: scope lists no assets')
    return a


def labels(sc, key):
    return {x['label'] for x in sc.get(key, [])}


def need_scope(sc, key, label):
    if label not in labels(sc, key):
        raise ScopeError(f'REFUSED: {key[:-1]} "{label}" is not in the authorized scope')


def attest(cid, title, ok, key, val, fix, unit=''):
    if val is None:
        rec(cid, title, 'NOT PROVIDED', 'no answer given, not assessed', fix)
    else:
        rec(cid, title, 'ATTESTED-PASS' if ok else 'ATTESTED-FAIL', f'client states {key}={val}{unit} (self-reported, not verified)', '' if ok else fix)


def months_since(d):
    y, m, _ = (int(x) for x in d.split('-'))
    t = datetime.date.today()
    return (t.year - y) * 12 + t.month - m


# ---------- 1. router / WiFi
def router_module(sc, intake, ev):
    for r in sc.get('routers', []):
        L = r['label']
        q = intake.get('routers', {}).get(L, {})
        e = ev.get('router_selfcheck', {}).get(L)
        p = f'RTR-{L}-'
        w = (q.get('wifi_security') or '').upper().replace('-', '').replace(' ', '')
        w = {'WPA3PERSONAL': 'WPA3', 'WPA2PSK': 'WPA2', 'WPA2PERSONAL': 'WPA2', 'WPA2WPA3': 'WPA2/WPA3'}.get(w, w)
        if e and e.get('wifi_security'):
            w2 = e['wifi_security'].upper()
            w2 = w2.replace('-', '').replace(' ', '')
            w = 'WPA3' if 'WPA3' in w2 else 'WPA2' if 'WPA2' in w2 else w2 if w2 in ('WPA', 'WEP', 'OPEN', 'NONE') else 'WPA' if 'WPA1' in w2 else w2
            src = 'measured by client-run script'
        else:
            src = 'client states'
        if not w:
            rec(p + '01', f'{L}: WiFi encryption WPA2/WPA3', 'NOT PROVIDED', 'no answer or script result', 'Use WPA3 (or WPA2-AES) with a long passphrase.')
        else:
            st = WIFI_OK.get(w) or WIFI_BAD.get(w, 'FAIL')
            rec(p + '01', f'{L}: WiFi encryption WPA2/WPA3', 'ATTESTED-PASS' if st == 'PASS' and src == 'client states' else st if st != 'PASS' else 'PASS',
                f'{src}: {w}', 'Switch to WPA3 or WPA2-AES. Never WEP/WPA/open.' if st != 'PASS' else '')
        attest(p + '02', f'{L}: default admin credentials changed', q.get('default_admin_credentials_changed') is True, 'default_admin_credentials_changed',
               q.get('default_admin_credentials_changed'), 'Change the router admin username/password to a unique long one.')
        attest(p + '03', f'{L}: WPS disabled', q.get('wps_enabled') is False, 'wps_enabled', q.get('wps_enabled'), 'Turn WPS off.')
        attest(p + '04', f'{L}: remote (WAN) administration disabled', q.get('remote_admin_enabled') is False, 'remote_admin_enabled', q.get('remote_admin_enabled'),
               'Disable remote admin, or restrict it to a VPN.')
        attest(p + '05', f'{L}: UPnP disabled', q.get('upnp_enabled') is False, 'upnp_enabled', q.get('upnp_enabled'), 'Disable UPnP unless a device needs it.')
        fw = q.get('firmware_date')
        attest(p + '06', f'{L}: firmware updated within 12 months', fw is not None and months_since(fw) <= 12, 'firmware_date', fw, 'Update router firmware; replace routers the vendor no longer supports.')
        attest(p + '07', f'{L}: guest/IoT devices on a separate network', q.get('guest_or_iot_separated') is True, 'guest_or_iot_separated', q.get('guest_or_iot_separated'),
               'Put guests and smart devices on a guest network.')
        if e:
            for port in e.get('open_gateway_ports', []):
                if port in RISKY:
                    rec(p + f'10-{port}', f'{L}: risky admin/service port {port} ({RISKY[port]}) reachable from the LAN', 'FAIL',
                        f'client-run script found TCP {port} open on gateway {e.get("gateway")}', f'Disable {RISKY[port]} on the router.')
            if e.get('admin_http_only') is True:
                rec(p + '11', f'{L}: admin page served over HTTPS', 'FAIL', 'client-run script: admin UI answers on HTTP only', 'Enable HTTPS admin if supported.')
            elif e.get('admin_http_only') is False:
                rec(p + '11', f'{L}: admin page served over HTTPS', 'PASS', 'client-run script: HTTPS available')


# ---------- 2. home/office network exposure
def network_module(sc, intake, ev):
    for n in sc.get('networks', []):
        L = n['label']
        q = intake.get('networks', {}).get(L, {})
        e = ev.get('exposure_selfcheck', {}).get(L)
        p = f'NET-{L}-'
        fwd = q.get('port_forwards')
        if fwd is None:
            rec(p + '01', f'{L}: inbound port forwards reviewed', 'NOT PROVIDED', 'client did not list router port forwards', 'Copy the port-forward table from the router admin page.')
        else:
            bad = [f for f in fwd if f.get('port') in RISKY]
            rec(p + '01', f'{L}: no risky services forwarded from the internet', 'ATTESTED-FAIL' if bad else 'ATTESTED-PASS',
                f'{len(fwd)} forward(s) listed by client' + (': ' + ', '.join(f'{b["port"]} {RISKY[b["port"]]}->{b.get("to", "?")}' for b in bad) if bad else ''),
                'Remove the forward or put the service behind a VPN.' if bad else '')
        if e:
            exposed = [x for x in e.get('listening', []) if x.get('bind') in ('0.0.0.0', '::', '*') and x.get('port') in RISKY]
            rec(p + '02', f'{L}: risky services not listening on all interfaces (host check)', 'FAIL' if exposed else 'PASS',
                f'client-run script on {e.get("host")}: {len(e.get("listening", []))} listening sockets' + (', risky: ' + ', '.join(f'{x["port"]} {RISKY[x["port"]]}' for x in exposed) if exposed else ''),
                'Bind the service to localhost or firewall it.' if exposed else '')
        else:
            rec(p + '02', f'{L}: host listening-services check', 'NOT PROVIDED', 'client did not run clientkit/exposure_selfcheck.py', 'Run the script on key machines and send the JSON.')
        attest(p + '03', f'{L}: network devices inventory kept', q.get('device_inventory') is True, 'device_inventory', q.get('device_inventory'), 'List every device and remove unknown ones.')
        attest(p + '04', f'{L}: VPN for any remote access', q.get('remote_access_via_vpn') is True, 'remote_access_via_vpn', q.get('remote_access_via_vpn'), 'Use a VPN instead of exposing services.')
        attest(p + '05', f'{L}: DNS filtering or secure DNS enabled', q.get('secure_dns') is True, 'secure_dns', q.get('secure_dns'), 'Enable DoH/DoT or a filtering resolver.')


# ---------- 3. mobile
def mobile_module(sc, intake, ev):
    for m in sc.get('mobiles', []):
        L = m['label']
        q = intake.get('mobiles', {}).get(L, {})
        p = f'MOB-{L}-'
        attest(p + '01', f'{L}: OS updated within 60 days', q.get('os_patch_date') is not None and months_since(q['os_patch_date']) <= 2, 'os_patch_date', q.get('os_patch_date'), 'Install the latest OS security update.')
        pin = q.get('lock_pin_length')
        attest(p + '02', f'{L}: screen lock with 6+ digit PIN or password', isinstance(pin, int) and pin >= 6, 'lock_pin_length', pin, 'Set a 6+ digit PIN or alphanumeric passcode.')
        attest(p + '03', f'{L}: device encryption on', q.get('encrypted') is True, 'encrypted', q.get('encrypted'), 'Enable device encryption.')
        attest(p + '04', f'{L}: encrypted backups enabled', q.get('backup_enabled') is True, 'backup_enabled', q.get('backup_enabled'), 'Turn on backups.')
        attest(p + '05', f'{L}: app permissions reviewed within 90 days', q.get('permissions_reviewed_days') is not None and q['permissions_reviewed_days'] <= 90, 'permissions_reviewed_days', q.get('permissions_reviewed_days'),
               'Review camera, mic, location, SMS and accessibility permissions.')
        attest(p + '06', f'{L}: no apps from unknown sources', q.get('unknown_sources_off') is True, 'unknown_sources_off', q.get('unknown_sources_off'), 'Disable install from unknown sources.')
        attest(p + '07', f'{L}: find-my / remote wipe enabled', q.get('remote_wipe') is True, 'remote_wipe', q.get('remote_wipe'), 'Enable Find My Device / Find My iPhone.')
        attest(p + '08', f'{L}: store-protection scanning on', q.get('store_protection') is True, 'store_protection', q.get('store_protection'), 'Enable Play Protect / equivalent.')


# ---------- 4. website: TLS/headers (assess.web_checks) + exposed files (single GET each, signature-matched)
EXPOSED = [
    ('/.git/HEAD', lambda b: b.lstrip().startswith('ref:'), 'Git metadata exposed: source and secrets can be downloaded.'),
    ('/.env', lambda b: '=' in b and '<html' not in b[:200].lower(), 'Environment file exposed: likely contains secrets.'),
    ('/.DS_Store', lambda b: b.startswith('\x00\x00\x00\x01Bud1'), 'Directory metadata exposed.'),
    ('/phpinfo.php', lambda b: 'phpinfo()' in b or 'PHP Version' in b, 'phpinfo page exposed.'),
    ('/wp-config.php.bak', lambda b: 'DB_PASSWORD' in b, 'WordPress config backup exposed.'),
    ('/server-status', lambda b: 'Apache Server Status' in b, 'Apache status page exposed.'),
    ('/backup.zip', lambda b: b.startswith('PK'), 'Backup archive exposed.'),
]


def web_module(sc, intake, ev, fetch=None):
    fetch = fetch or _fetch
    for u in sc.get('web', []):
        assess.web_checks(u, {'web': sc['web']})
        base = u.rstrip('/')
        bad = 0
        for path, sig, fix in EXPOSED:
            url = base + path
            if urllib.parse.urlparse(url).netloc != urllib.parse.urlparse(u).netloc:
                raise ScopeError('REFUSED: out of scope')
            code, body = fetch(url)
            if code == 200 and sig(body):
                bad += 1
                rec('WXP-' + path.strip('/.').replace('/', '-').replace('.', '-')[:12], f'{urllib.parse.urlparse(u).netloc}{path} not publicly readable', 'FAIL', f'GET {url} returned 200 with matching content signature', fix)
        rec('WXP-00', f'{urllib.parse.urlparse(u).netloc}: {len(EXPOSED)} well-known sensitive paths not exposed', 'FAIL' if bad else 'PASS',
            f'{len(EXPOSED)} single GET requests, content-signature matched (a 200 with unrelated content is not counted); {bad} exposed')


def _fetch(url):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'sekhem-assess/1 (authorized self-test)'})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.read(4096).decode('latin1')
    except urllib.error.HTTPError as e:
        return e.code, ''
    except Exception:
        return 0, ''


# ---------- 5. accounts
def account_module(sc, intake, ev):
    for a in sc.get('accounts', []):
        L = a['label']
        q = intake.get('accounts', {}).get(L, {})
        p = f'ACC-{L}-'
        mfa = q.get('mfa')
        rank = {'hardware_key': 3, 'passkey': 3, 'authenticator_app': 2, 'sms': 1, 'none': 0}
        attest(p + '01', f'{L}: MFA enabled (app, passkey or key; SMS is weak)', mfa in ('hardware_key', 'passkey', 'authenticator_app'), 'mfa', mfa,
               'Enable an authenticator app, passkey or hardware key.' + (' SMS-only MFA is better than none but can be SIM-swapped.' if mfa == 'sms' else ''))
        attest(p + '02', f'{L}: password manager with unique password', q.get('unique_password_in_manager') is True, 'unique_password_in_manager', q.get('unique_password_in_manager'), 'Use a password manager; one unique password per account.')
        attest(p + '03', f'{L}: recovery email/phone reviewed in last 12 months', q.get('recovery_reviewed') is True, 'recovery_reviewed', q.get('recovery_reviewed'), 'Check recovery options and remove old ones.')
        if not a.get('breach_check_consent'):
            rec(p + '04', f'{L}: breach exposure check', 'NOT PROVIDED', 'client did not consent to a breach check for this account', 'Ask the client to opt in, then use haveibeenpwned.com or clientkit/pwned_password_check.py.')
        else:
            n = ev.get('pwned', {}).get(L)
            if n is None:
                rec(p + '04', f'{L}: password not in known breaches', 'NOT PROVIDED', 'consent given but no result file entry', 'Client runs clientkit/pwned_password_check.py (password never leaves their machine) and sends the JSON.')
            else:
                rec(p + '04', f'{L}: password not in known breaches (HIBP Pwned Passwords, k-anonymity)', 'FAIL' if n > 0 else 'PASS',
                    f'client-run check: password seen {n} times in public breach corpora' if n else 'client-run check: not found', 'Change this password everywhere it is used.' if n else '')


MODULES = (router_module, network_module, mobile_module, web_module, account_module)


def run(sc, intake, ev):
    validate_scope(sc)
    assess.results.clear()
    for m in MODULES:
        m(sc, intake, ev)
    return list(assess.results)


def main():
    a = sys.argv
    g = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    sc = json.load(open(g('--scope')))
    intake = json.load(open(g('--intake')))
    evd = g('--evidence-dir')
    ev = {}
    if evd:
        for n in ('router_selfcheck', 'exposure_selfcheck', 'pwned'):
            fp = os.path.join(evd, n + '.json')
            if os.path.exists(fp):
                ev[n] = json.load(open(fp))
    run(sc, intake, ev)
    au = sc['authorization']
    scope = {'client': sc['client'], 'authorized_by': f"{au['signed_by']} (ref {au['reference']}, signed {au['signed_date']}, expires {au['expires']})",
             'date': datetime.date.today().isoformat(), 'web': sc.get('web', []), 'repo_path': 'n/a'}
    out = g('--out', os.path.join(ROOT, 'assessor', 'CLIENT_REPORT.md'))
    c = assess.report(scope, out)
    ep = out.replace('.md', '.evidence.jsonl')
    with open(ep, 'w') as f:
        for r in assess.results:
            f.write(json.dumps(r) + '\n')
        f.write(json.dumps({'inputs_sha256': {k: hashlib.sha256(json.dumps(v, sort_keys=True).encode()).hexdigest()[:16] for k, v in {'scope': sc, 'intake': intake, 'evidence': ev}.items()}}) + '\n')
    print(len(assess.results), 'rows', c, '->', out, ep)


if __name__ == '__main__':
    main()
