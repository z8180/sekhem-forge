"""Control mapping and priority scoring. Prefix-matched on control id.
Framework references are at category level (NIST CSF 2.0 category, CIS Controls v8 control number,
MITRE ATT&CK technique/mitigation ID, OWASP ASVS chapter). severity 1-5, effort 1 (minutes) - 3 (project)."""
MAP = [
    ('RTR-', dict(sev=4, effort=1, refs=['NIST CSF PR.PS', 'CIS v8 #4', 'ATT&CK M1042'])),
    ('NET-', dict(sev=4, effort=2, refs=['NIST CSF PR.IR', 'CIS v8 #12', 'ATT&CK T1133', 'ATT&CK M1030'])),
    ('MOB-', dict(sev=3, effort=1, refs=['NIST CSF PR.PS', 'CIS v8 #4', 'OWASP MASVS', 'ATT&CK M1006'])),
    ('ACC-', dict(sev=4, effort=1, refs=['NIST CSF PR.AA', 'CIS v8 #5', 'CIS v8 #6', 'ATT&CK M1032'])),
    ('WXP-', dict(sev=5, effort=1, refs=['ATT&CK T1190', 'ATT&CK T1552.001', 'NIST CSF PR.PS', 'OWASP ASVS V14'])),
    ('WEB-01', dict(sev=4, effort=1, refs=['NIST CSF PR.DS', 'CIS v8 #3', 'ATT&CK M1041'])),
    ('WEB-02', dict(sev=3, effort=1, refs=['NIST CSF PR.DS', 'CIS v8 #3', 'ATT&CK M1041'])),
    ('WEB-03', dict(sev=3, effort=1, refs=['NIST CSF PR.DS', 'OWASP ASVS V14', 'ATT&CK M1041'])),
    ('WEB-04', dict(sev=3, effort=2, refs=['NIST CSF PR.PS', 'OWASP ASVS V14'])),
    ('WEB-05', dict(sev=2, effort=1, refs=['NIST CSF PR.PS', 'OWASP ASVS V14'])),
    ('WEB-06', dict(sev=3, effort=1, refs=['NIST CSF PR.PS', 'OWASP ASVS V14'])),
    ('WEB-07', dict(sev=1, effort=1, refs=['NIST CSF PR.PS', 'OWASP ASVS V14'])),
    ('WEB-08', dict(sev=1, effort=1, refs=['NIST CSF PR.PS'])),
    ('WEB-09', dict(sev=4, effort=1, refs=['NIST CSF PR.DS', 'CIS v8 #3'])),
    ('WEB-10', dict(sev=4, effort=1, refs=['NIST CSF PR.DS', 'CIS v8 #3'])),
    ('WEB-0', dict(sev=2, effort=1, refs=['NIST CSF PR.PS'])),
    ('REPO-01', dict(sev=5, effort=2, refs=['ATT&CK T1552.001', 'NIST CSF PR.AA', 'CIS v8 #3'])),
    ('REPO-02', dict(sev=5, effort=2, refs=['ATT&CK T1195', 'NIST CSF GV.SC', 'CIS v8 #16'])),
    ('REPO-03', dict(sev=3, effort=1, refs=['ATT&CK T1195', 'NIST CSF PR.AA', 'CIS v8 #6'])),
    ('REPO-04', dict(sev=3, effort=2, refs=['ATT&CK T1195', 'NIST CSF GV.SC', 'CIS v8 #16'])),
    ('REPO-05', dict(sev=2, effort=1, refs=['ATT&CK T1195', 'NIST CSF GV.SC', 'CIS v8 #2'])),
    ('DEP-', dict(sev=4, effort=2, refs=['ATT&CK M1051', 'NIST CSF ID.RA', 'CIS v8 #7'])),
    ('POL-01', dict(sev=5, effort=2, refs=['ATT&CK M1032', 'NIST CSF PR.AA', 'CIS v8 #6'])),
    ('POL-02', dict(sev=3, effort=1, refs=['ATT&CK M1027', 'NIST CSF PR.AA', 'CIS v8 #5'])),
    ('POL-03', dict(sev=2, effort=1, refs=['ATT&CK M1027', 'NIST CSF PR.AA', 'CIS v8 #5'])),
    ('BKP-', dict(sev=4, effort=2, refs=['ATT&CK M1053', 'NIST CSF PR.DS', 'CIS v8 #11'])),
    ('PAT-', dict(sev=4, effort=2, refs=['ATT&CK M1051', 'NIST CSF ID.RA', 'CIS v8 #7'])),
    ('HYG-', dict(sev=2, effort=1, refs=['ATT&CK T1552.001', 'NIST CSF PR.PS', 'CIS v8 #4'])),
    ('APP-', dict(sev=3, effort=2, refs=['OWASP MASVS', 'NIST CSF PR.PS', 'CIS v8 #16'])),
    ('GH-', dict(sev=3, effort=1, refs=['NIST CSF PR.AA', 'CIS v8 #6'])),
]
STATUS_FACTOR = {'FAIL': 1.0, 'ATTESTED-FAIL': 1.0, 'NOT PROVIDED': 0.5}


import re
# client modules put the asset label in the middle of the id (RTR-home-03), so refine severity by (module, check number)
SUB = {('RTR', '01'): 5, ('RTR', '02'): 5, ('RTR', '04'): 5, ('RTR', '10'): 5, ('RTR', '03'): 3, ('RTR', '05'): 2, ('RTR', '06'): 4, ('RTR', '07'): 3, ('RTR', '11'): 3,
       ('NET', '01'): 5, ('NET', '02'): 5, ('NET', '03'): 2, ('NET', '04'): 4, ('NET', '05'): 2,
       ('MOB', '01'): 4, ('MOB', '02'): 4, ('MOB', '03'): 4, ('MOB', '04'): 3, ('MOB', '05'): 2, ('MOB', '06'): 4, ('MOB', '07'): 3, ('MOB', '08'): 2,
       ('ACC', '01'): 5, ('ACC', '02'): 4, ('ACC', '03'): 2, ('ACC', '04'): 5}


def lookup(cid):
    m2 = re.match(r'^(RTR|NET|MOB|ACC)-.+-(\d\d)(-\d+)?$', cid)
    if m2 and (m2.group(1), m2.group(2)) in SUB:
        base = next(m for pref, m in MAP if cid.startswith(m2.group(1) + '-'))
        return dict(base, sev=SUB[(m2.group(1), m2.group(2))])
    for pref, m in MAP:
        if cid.startswith(pref):
            return m
    return dict(sev=1, effort=2, refs=[])


def priority(cid, status):
    """Higher = fix sooner. severity x status factor / effort, scaled to 0-10."""
    f = STATUS_FACTOR.get(status)
    if f is None:
        return 0.0
    m = lookup(cid)
    return round(10 * (m['sev'] * f / m['effort']) / 5, 1)
