import datetime, json, os, sys, threading, unittest, http.server
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'clientkit'))
import assess, client, exposure_selfcheck, pwned_password_check

OK = {'reference': 'R1', 'signed_by': 'X', 'signed_date': '2026-01-01', 'expires': '2099-01-01'}


def st():
    return {r['id']: r['status'] for r in assess.results}


class Scope(unittest.TestCase):
    def test_missing_or_placeholder_authorization_refused(self):
        for a in ({}, {**OK, 'reference': 'REPLACE-ME'}, {**OK, 'signed_by': ''}):
            with self.assertRaises(SystemExit):
                client.validate_scope({'authorization': a, 'web': ['https://a.test/']})

    def test_expired_and_empty_scope_refused(self):
        with self.assertRaises(SystemExit):
            client.validate_scope({'authorization': {**OK, 'expires': '2020-01-01'}, 'web': ['https://a.test/']})
        with self.assertRaises(SystemExit):
            client.validate_scope({'authorization': OK})

    def test_valid(self):
        client.validate_scope({'authorization': OK, 'routers': [{'label': 'h'}]})

    def test_unlisted_asset_refused(self):
        with self.assertRaises(SystemExit):
            client.need_scope({'routers': [{'label': 'h'}]}, 'routers', 'other')

    def test_web_out_of_scope_refused(self):
        with self.assertRaises(SystemExit):
            assess.web_checks('https://evil.test/', {'web': ['https://a.test/']})


class Modules(unittest.TestCase):
    def setUp(self):
        assess.results.clear()

    def test_router_measured_overrides_and_flags_telnet(self):
        sc = {'routers': [{'label': 'h'}]}
        client.router_module(sc, {'routers': {'h': {'wifi_security': 'WPA3', 'wps_enabled': True}}},
                             {'router_selfcheck': {'h': {'gateway': '1.1.1.1', 'open_gateway_ports': [23, 443], 'wifi_security': 'WEP', 'admin_http_only': False}}})
        s = st()
        self.assertEqual(s['RTR-h-01'], 'FAIL')  # measured WEP beats the claimed WPA3
        self.assertEqual(s['RTR-h-10-23'], 'FAIL')
        self.assertEqual(s['RTR-h-03'], 'ATTESTED-FAIL')
        self.assertEqual(s['RTR-h-02'], 'NOT PROVIDED')

    def test_router_clean(self):
        sc = {'routers': [{'label': 'h'}]}
        q = {'wifi_security': 'WPA3', 'default_admin_credentials_changed': True, 'wps_enabled': False, 'remote_admin_enabled': False, 'upnp_enabled': False,
             'firmware_date': datetime.date.today().strftime('%Y-%m-01'), 'guest_or_iot_separated': True}
        client.router_module(sc, {'routers': {'h': q}}, {})
        self.assertTrue(all(v in ('ATTESTED-PASS',) for v in st().values()), st())

    def test_network(self):
        sc = {'networks': [{'label': 'n'}]}
        client.network_module(sc, {'networks': {'n': {'port_forwards': [{'port': 3389}]}}}, {'exposure_selfcheck': {'n': {'host': 'h', 'listening': [{'bind': '0.0.0.0', 'port': 445}, {'bind': '127.0.0.1', 'port': 6379}]}}})
        self.assertEqual(st()['NET-n-01'], 'ATTESTED-FAIL')
        self.assertEqual(st()['NET-n-02'], 'FAIL')  # 445 exposed; 6379 on localhost is fine

    def test_mobile(self):
        client.mobile_module({'mobiles': [{'label': 'p'}]}, {'mobiles': {'p': {'lock_pin_length': 4, 'encrypted': True}}}, {})
        s = st()
        self.assertEqual(s['MOB-p-02'], 'ATTESTED-FAIL'); self.assertEqual(s['MOB-p-03'], 'ATTESTED-PASS'); self.assertEqual(s['MOB-p-01'], 'NOT PROVIDED')

    def test_accounts_consent_and_pwned(self):
        sc = {'accounts': [{'label': 'a', 'breach_check_consent': True}, {'label': 'b'}]}
        client.account_module(sc, {'accounts': {'a': {'mfa': 'sms'}}}, {'pwned': {'a': 5}})
        s = st()
        self.assertEqual(s['ACC-a-01'], 'ATTESTED-FAIL'); self.assertEqual(s['ACC-a-04'], 'FAIL'); self.assertEqual(s['ACC-b-04'], 'NOT PROVIDED')

    def test_exposed_files_signature_matching(self):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = b'ref: refs/heads/main\n' if self.path == '/.git/HEAD' else b'<html>soft 404 DB_PASSWORD</html>' if self.path == '/wp-config.php.bak' else b'nope'
                self.send_response(200 if self.path in ('/.git/HEAD', '/wp-config.php.bak') else 404)
                self.end_headers(); self.wfile.write(body)

            def log_message(self, *a):
                pass
        srv = http.server.HTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f'http://127.0.0.1:{srv.server_port}'
        orig = assess.web_checks
        assess.web_checks = lambda u, s: None
        try:
            client.web_module({'web': [base + '/']}, {}, {})
        finally:
            assess.web_checks = orig
            srv.shutdown()
        s = st()
        self.assertEqual(s['WXP-git-HEAD'], 'FAIL')
        self.assertEqual(s['WXP-00'], 'FAIL')
        self.assertEqual(sum(1 for k in s if k.startswith('WXP-') and k != 'WXP-00'), 2)  # git HEAD and the backup that contains DB_PASSWORD

    def test_full_run_and_report_has_no_overclaim(self):
        here = os.path.join(os.path.dirname(__file__), 'samples')
        sc = json.load(open(os.path.join(here, 'sample_scope.json'))); sc['web'] = []
        rows = client.run(sc, json.load(open(os.path.join(here, 'sample_intake.json'))), {})
        self.assertGreater(len(rows), 25)
        import tempfile
        o = tempfile.mktemp(suffix='.md'); assess.report({'client': 'c', 'authorized_by': 'a', 'date': 'd', 'web': [], 'repo_path': 'n/a'}, o)
        t = open(o).read().lower()
        self.assertNotIn('unhackable"', t.replace('"unhackable"', '')); self.assertNotIn('repository scope', t)


class Kit(unittest.TestCase):
    def test_ss_parse(self):
        rows = exposure_selfcheck.parse_ss('tcp LISTEN 0 128 0.0.0.0:445 0.0.0.0:*\ntcp LISTEN 0 128 [::1]:5432 [::]:*\n')
        self.assertEqual([(r['bind'], r['port']) for r in rows], [('0.0.0.0', 445), ('::1', 5432)])

    def test_pwned_k_anonymity(self):
        sent = []
        body = 'AAAAA:1\n' + pwned_password_check.hashlib.sha1(b'password').hexdigest().upper()[5:] + ':99\n'
        n = pwned_password_check.check('password', lambda pre: (sent.append(pre), body)[1])
        self.assertEqual(n, 99); self.assertEqual(len(sent[0]), 5)
        self.assertEqual(pwned_password_check.check('zzz-not-there', lambda pre: 'AAAAA:1\n'), 0)


if __name__ == '__main__':
    unittest.main()


class Priority(unittest.TestCase):
    def test_measured_exposure_outranks_hygiene(self):
        import mapping
        self.assertGreater(mapping.priority('RTR-home-10-23', 'FAIL'), mapping.priority('RTR-home-05', 'ATTESTED-FAIL'))
        self.assertGreater(mapping.priority('ACC-x-01', 'ATTESTED-FAIL'), mapping.priority('ACC-x-03', 'ATTESTED-FAIL'))
