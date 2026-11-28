---
name: elevenlabs-voice-tools
description: Set up the Do-It Line ElevenLabs voice agent - system prompt, the three webhook tools (start_task, check_task, answer_task), the /call widget page and the FastAPI endpoints they hit. Use when configuring the agent, writing /tools/* endpoints, or debugging tool calls.
---

# ElevenLabs Agents for Do-It Line

Docs: https://elevenlabs.io/docs/eleven-agents/customization/tools/webhook-tools. **The exact webhook request body, timeout and retry behaviour were not verified.** Log the raw request body on the first call and adapt your parsing to it.

## Agent setup (ElevenLabs dashboard; no code needed)
- **First message:** "Hello, this is Do-It Line. What can I get done for you today?"
- **System prompt:**
  > You help people get council tasks done online. Supported tasks: bin collection day (`bin_day`) and missed-bin report (`missed_bin`). Collect the postcode and house number (and bin type for missed bins), read them back, and get a clear yes before calling `start_task`. While the task runs, say a short reassuring line and call `check_task` about every 10 seconds. If the status is `needs_input`, ask the question in plain words, then call `answer_task` with the caller's reply. When the status is `done`, read the result and spell the reference slowly, character by character. If it is `failed`, say a volunteer will call back. Never ask for passwords, bank or card details. For emergencies, tell the caller to ring 999, or 111 for urgent health issues. For a gas smell, tell them to ring 0800 111 999 now. Speak simply and kindly.
- **Tools:** 3 webhook tools, all `POST` to `{PUBLIC_URL}/tools/...`, as below. Give each parameter a clear description, because the LLM fills them from those descriptions.

| Tool | Body params | Response JSON |
|---|---|---|
| `start_task` | `task_type` (enum `bin_day`, `missed_bin`), `postcode`, `house_number`, `bin_type` (optional), `caller_name` (optional) | `{"task_id": "...", "status": "working", "say": "I'm on it, this takes a minute or two."}` |
| `check_task` | `task_id` | `{"status": "working, needs_input, done or failed", "question": "...", "result": "...", "reference": "..."}` |
| `answer_task` | `task_id`, `answer` | `{"status": "working"}` |

Optional: a shared-secret header (for example `X-Tool-Secret`) checked in FastAPI.

## FastAPI endpoints (they must return within seconds)
```python
@app.post("/tools/start_task")
async def start_task(req: Request):
    body = await req.json(); log.info("start_task raw %s", body)   # learn the payload shape
    task_id = create_task(body)                                     # insert into the SQLite tasks table
    threading.Thread(target=run_task, args=(task_id,), daemon=True).start()   # H work happens off-request
    return {"task_id": task_id, "status": "working", "say": "I'm on it, this takes a minute or two."}
```
`check_task` reads the row. `answer_task` saves the answer and sets the status back to `working`; the worker thread picks it up and resumes H.

## Widget page `/call`
Embed the ElevenLabs Conversational AI widget with your agent ID. Copy the embed snippet from the agent's "Widget" tab in the dashboard rather than writing it by hand. Put a big title, "Do-It Line", above it, and the dashboard link below.

## Gotchas
- Webhook tools need a **public HTTPS URL** (the cloudflared tunnel). Update the tool URLs whenever the tunnel URL changes.
- Long H runs: never block inside a tool call. Always use start, then check.
- Test the tools with curl before wiring up the agent.
