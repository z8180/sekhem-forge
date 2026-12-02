#!/usr/bin/env python3
"""Run by the client on their own machine: lists locally listening sockets (read-only, no network traffic)."""
import argparse, json, platform, re, subprocess, sys


def listening():
    out = subprocess.run(['ss', '-lntuH'], capture_output=True, text=True).stdout
    return parse_ss(out)


def parse_ss(out):
    rows = []
    for line in out.splitlines():
        f = line.split()
        if len(f) < 5:
            continue
        m = re.match(r'^(.*):(\d+)$', f[4])
        if m:
            bind = m.group(1).strip('[]')
            rows.append({'proto': f[0], 'bind': bind if bind else '*', 'port': int(m.group(2))})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--i-own-this-network', action='store_true', required=True)
    ap.add_argument('--label', required=True)
    a = ap.parse_args()
    try:
        rows = listening()
    except FileNotFoundError:
        sys.exit('ss not found; on Windows/macOS list listening ports with netstat and add them by hand to the intake')
    print(json.dumps({a.label: {'host': platform.node(), 'listening': rows}}, indent=1))


if __name__ == '__main__':
    main()
