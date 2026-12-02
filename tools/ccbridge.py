#!/usr/bin/env python3
"""Agent-side bridge for the app's control panel (private repo, e.g. z8180/forge-inbox).
  ccbridge.py pending            -> JSON: new requests, requests the brain flagged as escalated (answer them with reply), latest approvals
  ccbridge.py reply ID STATUS    -> reads the reply text from stdin. STATUS: working|needs_approval|done|failed
        [--ask "what needs approval"]
Env: CC_REPO (owner/name), CC_TOKEN_FILE (path to a token file). Stdlib only. Never prints the token."""
import base64, json, os, sys, urllib.request, urllib.error

STATUSES = {"working", "needs_approval", "done", "failed"}


def _call(method, path, body=None):
    repo = os.environ["CC_REPO"]
    tok = open(os.environ["CC_TOKEN_FILE"]).read().strip()
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/contents/{path}", method=method,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def _dir(p):
    d = _call("GET", p)
    return d if isinstance(d, list) else []


def _read(p):
    d = _call("GET", p)
    return json.loads(base64.b64decode(d["content"])) if d else None


def pending():
    done = {f["name"] for f in _dir("responses")}
    reqs = [_read(f["path"]) for f in _dir("requests") if f["name"] not in done]
    last = {}
    for f in _dir("approvals"):
        a = _read(f["path"])
        if a:
            last[a["id"]] = a if a["id"] not in last or a["ts"] > last[a["id"]]["ts"] else last[a["id"]]
    esc = []
    for f in _dir("responses"):
        r = _read(f["path"])
        if r and r.get("status") == "escalated":
            q = _read("requests/" + f["name"])
            if q:
                esc.append(q)
    return {"new": [r for r in reqs if r], "escalated": esc, "approvals": list(last.values())}


def build_response(status, reply, ask=""):
    if status not in STATUSES:
        raise ValueError("bad status")
    return {"status": status, "reply": reply, "ask": ask}


def reply(rid, status, text, ask=""):
    if not rid.replace("-", "").isalnum():
        raise ValueError("bad id")
    path = f"responses/{rid}.json"
    cur = _call("GET", path)
    body = {"message": f"reply {rid}", "content": base64.b64encode(json.dumps(build_response(status, text, ask)).encode()).decode()}
    if cur:
        body["sha"] = cur["sha"]
    _call("PUT", path, body)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["pending"]:
        print(json.dumps(pending(), ensure_ascii=False, indent=1))
    elif a[:1] == ["reply"] and len(a) >= 3:
        ask = a[a.index("--ask") + 1] if "--ask" in a else ""
        reply(a[1], a[2], sys.stdin.read(), ask)
    else:
        print(__doc__)
