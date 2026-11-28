"""Thin client for the H Agents API (raw HTTP; endpoints verified with scripts/check_h.py)."""
import os, re, time
import httpx

BASE = os.environ.get("HAI_BASE_URL", "https://agp.eu.hcompany.ai/api/v2").rstrip("/")
AGENT = os.environ.get("HAI_AGENT", "h/web-surfer-flash")
STRONG_AGENT = "h/web-surfer-pro"  # used for retries
NUDGE_SECONDS = 30  # no new agent step for this long while "running" = probably stuck in a reply loop -> nudge it
STALL_SECONDS = 45  # still no new step ~15 s after the nudge -> give up (nudges rarely break the reply loop)
NUDGE = ("You seem to be stuck sending your reply. Stop and reply now, with nothing else first, in the exact format your "
         "instructions asked for: a line starting NEEDS_INPUT:, CONFIRM:, REFERENCE:, NEXT: or VERIFIED: (whichever applies).")
TERMINAL = {"completed", "failed", "timed_out", "interrupted", "idle"}


def _h():
    return {"Authorization": f"Bearer {os.environ['HAI_API_KEY']}", "Content-Type": "application/json"}


def start(prompt: str, keep_alive: int = 0, agent: str = "") -> dict:
    """keep_alive > 0: the session goes 'idle' after replying and waits that many seconds for a follow-up message."""
    body = {"agent": agent or AGENT, "messages": prompt}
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


def _poll(session_id: str, finished, max_seconds: int, on_tick=None, on_nudge=None) -> dict:
    """Poll until finished(state, full) is true, the session ends, or it stalls.
    A stalled agent is first nudged with a message; only if it stays stuck is the session closed."""
    t0 = last_change = time.time()
    last_steps, stalled, nudged = None, False, False
    while time.time() - t0 < max_seconds:
        time.sleep(3)
        st = httpx.get(f"{BASE}/sessions/{session_id}/status", headers=_h(), timeout=30).json()
        state = st.get("status") if isinstance(st, dict) else str(st)
        steps = st.get("steps") if isinstance(st, dict) else None
        if on_tick:
            on_tick(state)
        if steps != last_steps:
            last_steps, last_change = steps, time.time()
        if state in ("failed", "timed_out", "interrupted"):
            break
        if state in ("idle", "completed"):
            full = httpx.get(f"{BASE}/sessions/{session_id}", headers=_h(), timeout=30).json()
            if finished(state, full):
                full["_seconds"] = round(time.time() - t0, 1)
                full["_nudged"] = nudged
                return full
        quiet = time.time() - last_change
        if state == "running" and quiet > NUDGE_SECONDS and not nudged:
            nudged = True
            try:
                send(session_id, NUDGE)
                if on_nudge:
                    on_nudge()
            except Exception:
                pass
        if state == "running" and quiet > STALL_SECONDS:
            stalled = True
            close(session_id)
            break
    full = httpx.get(f"{BASE}/sessions/{session_id}", headers=_h(), timeout=30).json()
    full["_seconds"] = round(time.time() - t0, 1)
    full["_stalled"] = stalled
    full["_nudged"] = nudged
    return full


def next_turn(session_id: str, prev_answer: str, max_seconds: int = 300, on_nudge=None) -> dict:
    """After send(): wait until the agent has produced a NEW answer."""
    return _poll(session_id, lambda s, f: bool(answer_of(f)) and answer_of(f) != prev_answer, max_seconds, on_nudge=on_nudge)


def close(session_id: str) -> None:
    try:
        httpx.delete(f"{BASE}/sessions/{session_id}", headers=_h(), timeout=15)
    except Exception:
        pass


def wait(session_id: str, max_seconds: int = 300, on_tick=None, on_nudge=None) -> dict:
    return _poll(session_id, lambda s, f: True, max_seconds, on_tick, on_nudge)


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
