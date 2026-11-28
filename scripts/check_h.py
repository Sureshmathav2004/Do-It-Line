"""Check the H API key: list available agents, then run one tiny browser task.

Usage:  python scripts/check_h.py            (key check + agent list)
        python scripts/check_h.py --run      (also runs a short h/web-surfer-flash session)
"""
import json, os, sys, time, urllib.request, urllib.error
from pathlib import Path

env = Path(__file__).resolve().parent.parent / ".env"
for line in env.read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())

KEY = os.environ.get("HAI_API_KEY", "")
BASE = os.environ.get("HAI_BASE_URL", "https://agp.eu.hcompany.ai/api/v2").rstrip("/")
if not KEY:
    sys.exit("HAI_API_KEY is empty in .env - create a key at https://platform.hcompany.ai/settings/api-keys")


def call(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")[:500]


status, agents = call("GET", "/agents")
print(f"GET /agents -> {status}")
if status != 200:
    sys.exit(f"Key or base URL problem: {agents}\nIf your account is US, set HAI_BASE_URL=https://agp.hcompany.ai/api/v2")
items = agents.get("items", agents.get("data", agents)) if isinstance(agents, dict) else agents
for a in items if isinstance(items, list) else []:
    print(" -", a.get("name") or a.get("id") or a)

if "--run" in sys.argv:
    status, s = call("POST", "/sessions", {"agent": "h/web-surfer-flash",
                                          "messages": "Go to https://example.com and reply only: TITLE: <the page heading>"})
    print(f"POST /sessions -> {status}")
    if status not in (200, 201):
        sys.exit(s)
    sid = s["id"]
    print("live view:", s.get("agent_view_url"))
    t0 = time.time()
    while True:
        time.sleep(5)
        _, st = call("GET", f"/sessions/{sid}/status")
        state = st.get("status") if isinstance(st, dict) else st
        print(f"  {int(time.time() - t0)}s  {state}")
        if state in ("completed", "failed", "timed_out", "interrupted", "idle"):
            break
    _, full = call("GET", f"/sessions/{sid}")
    print("answer:", full.get("latest_answer") if isinstance(full, dict) else full)
    print(f"total {int(time.time() - t0)}s")
