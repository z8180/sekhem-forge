#!/usr/bin/env python3
"""Pwned Passwords k-anonymity check. The password stays on this machine; only the first 5 hex chars of its SHA-1 are sent."""
import argparse, getpass, hashlib, json, urllib.request


def count_in_range(suffix, body):
    for line in body.splitlines():
        h, _, n = line.strip().partition(':')
        if h.upper() == suffix:
            return int(n)
    return 0


def check(password, fetch=None):
    h = hashlib.sha1(password.encode()).hexdigest().upper()
    pre, suf = h[:5], h[5:]
    body = (fetch or _fetch)(pre)
    return count_in_range(suf, body)


def _fetch(prefix):
    req = urllib.request.Request('https://api.pwnedpasswords.com/range/' + prefix, headers={'User-Agent': 'sekhem-clientkit', 'Add-Padding': 'true'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--label', required=True)
    a = ap.parse_args()
    n = check(getpass.getpass('Password to check (hidden, not stored): '))
    print(json.dumps({a.label: n}))


if __name__ == '__main__':
    main()
