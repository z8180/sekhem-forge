#!/usr/bin/env python3
"""Run by the client on their own LAN. Looks only at the default gateway (their router)."""
import argparse, json, shutil, socket, subprocess, sys

PORTS = [21, 23, 80, 443, 7547, 8080, 8291]


def gateway():
    try:
        for line in open('/proc/net/route').read().splitlines()[1:]:
            f = line.split()
            if f[1] == '00000000':
                b = bytes.fromhex(f[2])[::-1]
                return '.'.join(str(x) for x in b)
    except OSError:
        pass
    return None


def wifi():
    if shutil.which('nmcli'):
        out = subprocess.run(['nmcli', '-t', '-f', 'ACTIVE,SSID,SECURITY', 'dev', 'wifi'], capture_output=True, text=True).stdout
        for line in out.splitlines():
            if line.startswith('yes:'):
                return line.split(':', 2)[2] or 'NONE'
    return None


def tcp_open(host, port, t=1.5):
    try:
        with socket.create_connection((host, port), timeout=t):
            return True
    except OSError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--i-own-this-network', action='store_true', required=True)
    ap.add_argument('--label', required=True)
    ap.add_argument('--gateway')
    a = ap.parse_args()
    gw = a.gateway or gateway()
    if not gw:
        sys.exit('could not find the default gateway; pass --gateway')
    op = [p for p in PORTS if tcp_open(gw, p)]
    res = {'gateway': gw, 'open_gateway_ports': op, 'wifi_security': wifi(),
           'admin_http_only': (80 in op or 8080 in op) and 443 not in op if op else None}
    print(json.dumps({a.label: res}, indent=1))


if __name__ == '__main__':
    main()
