"""Thin client for the H Agents API (raw HTTP; endpoints verified with scripts/check_h.py)."""
import os, re, time
import httpx

BASE = os.environ.get("HAI_BASE_URL", "https://agp.eu.hcompany.ai/api/v2").rstrip("/")
AGENT = os.environ.get("HAI_AGENT", "h/web-surfer-flash")
TERMINAL = {"completed", "failed", "timed_out", "interrupted", "idle"}


def _h():
    return {"Authorization": f"Bearer {os.environ['HAI_API_KEY']}", "Content-Type": "application/json"}


def start(prompt: str) -> dict:
    r = httpx.post(f"{BASE}/sessions", headers=_h(), timeout=30,
                   json={"agent": AGENT, "messages": prompt})
    r.raise_for_status()
    return r.json()  # id, status, agent_view_url


def wait(session_id: str, max_seconds: int = 300, on_tick=None) -> dict:
    t0 = time.time()
    while time.time() - t0 < max_seconds:
        time.sleep(3)
        st = httpx.get(f"{BASE}/sessions/{session_id}/status", headers=_h(), timeout=30).json()
        state = st.get("status") if isinstance(st, dict) else str(st)
        if on_tick:
            on_tick(state)
        if state in TERMINAL:
            break
    full = httpx.get(f"{BASE}/sessions/{session_id}", headers=_h(), timeout=30).json()
    full["_seconds"] = round(time.time() - t0, 1)
    return full


def answer_of(full: dict) -> str:
    a = full.get("latest_answer") or full.get("answer") or ""
    return a if isinstance(a, str) else str(a)


def parse(ans: str) -> dict:
    out = {}
    for key in ("NEEDS_INPUT", "REFERENCE", "PATH", "VERIFIED", "URL"):
        m = re.search(rf"{key}:\s*(.+)", ans or "")
        if m:
            out[key.lower()] = m.group(1).strip()
    out["next"] = re.findall(r"NEXT:\s*(.+)", ans or "")
    out["not_found"] = "NOT_FOUND" in (ans or "")
    return out
