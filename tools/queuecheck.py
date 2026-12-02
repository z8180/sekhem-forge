#!/usr/bin/env python3
"""Validate film/QUEUE.json structure. Exit 1 on problems."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OK_STATUS = {'pending', 'staged', 'running', 'done', 'failed', 'redo'}

def check(path):
    errs = []
    d = json.load(open(path))
    ids = set()
    for s in d.get('shots', []):
        i = s.get('id')
        if not i: errs.append('shot without id'); continue
        if i in ids: errs.append(f'duplicate id {i}')
        ids.add(i)
        if s.get('status') not in OK_STATUS and not str(s.get('status')).startswith('redo'): errs.append(f'{i}: bad status {s.get("status")}')
        if s.get('status') == 'done' and s.get('clip') and not os.path.exists(os.path.join(ROOT, s['clip'])):
            errs.append(f'{i}: clip file missing {s["clip"]}')
    return errs, len(ids)

if __name__ == '__main__':
    errs, n = check(os.path.join(ROOT, 'film', 'QUEUE.json'))
    print(f'{n} shots checked, {len(errs)} problems')
    for e in errs: print(' -', e)
    sys.exit(1 if errs else 0)
