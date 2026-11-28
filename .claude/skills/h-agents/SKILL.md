---
name: h-agents
description: How to run H Company computer-use agents (Agents API, hai-agents SDK) for Do-It Line - starting Doer/Checker browser sessions, polling, parsing strict replies, live-view links, resuming with a caller's answer. Use when writing or debugging h_runner.py or anything that calls H.
---

# H Agents API for Do-It Line

Source: H docs index https://hub.hcompany.ai/llms.txt (quickstart, sessions, observe-and-steer, plans-and-limits). Checked 28 Nov 2026. **Open the docs if a call fails; don't guess.**

## Basics
- `pip install hai-agents` (Python 3.10 or later). Auth: env var `HAI_API_KEY` (Bearer). Keys: platform.hcompany.ai/settings/api-keys.
- Base URL: EU `https://agp.eu.hcompany.ai/api/v2` (default); US `https://agp.hcompany.ai/api/v2`.
- Agent: `h/web-surfer-flash` (fastest). `h/web-surfer-pro` if flash fails a task.
- **The cloud browser cannot reach localhost.** Every URL you give H must be the public tunnel URL (`PUBLIC_URL`).

## Calls
```python
from hai_agents import Client
client = Client()                       # reads HAI_API_KEY
# blocking (CLI tests)
r = client.run_session(agent="h/web-surfer-flash", messages=prompt)
print(r.status, r.answer)
# non-blocking (the app)
s = client.start_session(agent="h/web-surfer-flash", messages=prompt)
session_id = s.id
```
Raw HTTP equivalent: `POST /sessions` with `{"agent": "h/web-surfer-flash", "messages": "..."}`. It returns 201 with `id`, `status` and `agent_view_url`.

## Getting results
- Poll `GET /sessions/{id}/status` until a terminal state (`completed`, `failed`, `timed_out`, `interrupted`; `idle` for interactive sessions), then `GET /sessions/{id}` and read `latest_answer`.
- Or use `session.wait_for_completion()` in a background thread, or `session.stream()`.
- Live view for the dashboard: `agent_view_url` (needs the key). For judges, use `POST /sessions/{id}/share`, which gives a public link.
- Cap runs with `max_steps` and `max_time_s` so a wandering agent can't stall the demo.

## Strict reply contract (parse with regex; anything else counts as failure)
| Prompt | Expected reply |
|---|---|
| Doer, missed bin | `NEEDS_INPUT: <question>`, or `REFERENCE: ELM-12345` plus `PATH: Home > Bins and recycling > Report a missed collection` |
| Doer, bin day | one or more `NEXT: <bin type> on <date>` lines |
| Checker | `VERIFIED: <status>` or `NOT_FOUND` |

```python
import re
def parse(ans: str) -> dict:
    out = {}
    for key in ("NEEDS_INPUT", "REFERENCE", "PATH", "VERIFIED"):
        m = re.search(rf"{key}:\s*(.+)", ans or "")
        if m: out[key.lower()] = m.group(1).strip()
    out["next"] = re.findall(r"NEXT:\s*(.+)", ans or "")
    out["not_found"] = "NOT_FOUND" in (ans or "")
    return out
```

## Resuming after NEEDS_INPUT (the caller's answer)
1. **Try first:** send a follow-up message to the same session (see "observe-and-steer" in the docs for the exact endpoint or SDK method).
2. **Fallback, reliable:** start a new session with the original prompt plus `"Answer to '<question>': <answer>. Use it when the form asks."` A route hint makes this fast.

## Limits
- Free tier: 3 sessions at once, which covers the Doer and Checker. Cloud starts: 10 per minute per user.
- Over the limit, sessions queue. Pass `queue: false` to get a 429 error instead.
