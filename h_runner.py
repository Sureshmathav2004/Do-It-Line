"""Thin client for the H Agents API (raw HTTP; endpoints verified with scripts/check_h.py)."""
import os, re, time
import httpx

BASE = os.environ.get("HAI_BASE_URL", "https://agp.eu.hcompany.ai/api/v2").rstrip("/")
AGENT = os.environ.get("HAI_AGENT", "h/web-surfer-flash")
TERMINAL = {"completed", "failed", "timed_out", "interrupted", "idle"}


def _h():
    return {"Authorization": f"Bearer {os.environ['HAI_API_KEY']}", "Content-Type": "application/json"}


def start(prompt: str, keep_alive: int = 0) -> dict:
    """keep_alive > 0: the session goes 'idle' after replying and waits that many seconds for a follow-up message."""
    body = {"agent": AGENT, "messages": prompt}
    if keep_alive:
        body["idle_timeout_s"] = keep_alive
    r = httpx.post(f"{BASE}/sessions", headers=_h(), timeout=30, json=body)
    r.raise_for_status()
    return r.json()  # id, status, agent_view_url


def send(session_id: str, message: str) -> None:
    """Continue the SAME agent, in the same browser, with a follow-up message."""
    r = httpx.post(f"{BASE}/sessions/{session_id}/messages", headers=_h(), timeout=30,
                   json={"type": "user_message", "message": message})
    r.raise_for_status()


def next_turn(session_id: str, prev_answer: str, max_seconds: int = 300) -> dict:
    """After send(): wait until the agent has produced a new answer and is idle (or finished)."""
    t0 = time.time()
    while time.time() - t0 < max_seconds:
        time.sleep(3)
        full = httpx.get(f"{BASE}/sessions/{session_id}", headers=_h(), timeout=30).json()
        state = full.get("status")
        state = state.get("status") if isinstance(state, dict) else state
        if state in ("failed", "timed_out", "interrupted"):
            break
        if state in ("idle", "completed") and answer_of(full) and answer_of(full) != prev_answer:
            break
    full["_seconds"] = round(time.time() - t0, 1)
    return full


def close(session_id: str) -> None:
    try:
        httpx.delete(f"{BASE}/sessions/{session_id}", headers=_h(), timeout=15)
    except Exception:
        pass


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
    for key in ("NEEDS_INPUT", "CONFIRM", "REFERENCE", "PATH", "VERIFIED", "URL", "CANCELLED"):
        m = re.search(rf"{key}:\s*(.+)", ans or "")
        if m:
            # the agent sometimes puts several fields on one line: keep only this field's text
            val = re.split(r"[\s,;]*\b(?:NEEDS_INPUT|CONFIRM|REFERENCE|PATH|VERIFIED|URL|CANCELLED):", m.group(1))[0]
            out[key.lower()] = val.strip(" ,;")
    out["next"] = re.findall(r"NEXT:\s*(.+)", ans or "")
    out["not_found"] = "NOT_FOUND" in (ans or "")
    return out
