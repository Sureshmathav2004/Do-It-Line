"""Update the existing Do-It Line agent's prompt and turn settings (keeps its tools).
Usage: python scripts/update_elevenlabs.py
"""
import os, sys
from pathlib import Path
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from setup_elevenlabs import PROMPT as BASE_PROMPT  # noqa: E402  (also loads .env)

API = "https://api.elevenlabs.io/v1/convai"
H = {"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"}
AID = os.environ["ELEVENLABS_AGENT_ID"]

WAITING = """
While a task is running:
- After start_task, tell the caller in one sentence that an agent is now using the council website for them, and that it takes about a minute.
- Whenever there is a pause, call check_task. If it returns a "say" update, tell the caller that update in your own words, in one short sentence. Do not repeat the same update twice in a row; if nothing changed, say something brief and warm like "Nearly there".
- Never ask "Are you still there?" or "Are you still with me?" while a task is running. The caller is waiting for you.
- Keep each update to one sentence.

Ending the call:
- When the task is done: give the result, read any reference slowly character by character, offer to repeat it once, then ask "Is there anything else I can help with?"
- If the caller wants another task, start again from step 1.
- If the caller says no, says goodbye or thanks you, give a one-sentence summary (for example "So that's your missed recycling bin reported, reference E-L-M 5-1-6-6-8"), say a warm goodbye, then call the end_call tool.
- If the task failed: say a volunteer will call them back, confirm you have their details, say goodbye, then call end_call.
- Never call end_call while a task is still running or before the caller has heard their result.
"""

from setup_elevenlabs import TOOLS, URL  # noqa: E402

agent = httpx.get(f"{API}/agents/{AID}", headers=H, timeout=30).json()
# refresh each tool's schema/URL in place (same tool IDs)
for tid in agent["conversation_config"]["agent"]["prompt"].get("tool_ids") or []:
    cur = httpx.get(f"{API}/tools/{tid}", headers=H, timeout=30).json()["tool_config"]
    for name, desc, props, req in TOOLS:
        if cur["name"] == name:
            cur.update(description=desc)
            cur["api_schema"].update(url=f"{URL}/tools/{name}",
                                     request_body_schema={"type": "object", "properties": props, "required": req})
            r = httpx.patch(f"{API}/tools/{tid}", headers=H, json={"tool_config": cur}, timeout=30)
            print("tool", name, r.status_code, "" if r.is_success else r.text[:300])
prompt = agent["conversation_config"]["agent"]["prompt"]
prompt.pop("tools", None)  # API rejects both "tools" and "tool_ids"; keep the IDs
prompt.setdefault("built_in_tools", {})["end_call"] = {
    "type": "system", "name": "end_call",
    "description": "Hang up after the caller has heard their result and has nothing else to ask, or has said goodbye.",
    "params": {"system_tool_type": "end_call"}}
prompt["prompt"] = BASE_PROMPT.replace("Then call check_task about every 10 seconds, saying a short reassuring line in between (e.g. \"Still working on it, the website is loading\").",
                                       "Then keep checking progress as described below.") + WAITING + \
                   next((prompt["prompt"][prompt["prompt"].index(m):] for m in ("\nCancelling:", "\nLanguages:") if m in prompt["prompt"]), "")
patch = {"conversation_config": {"agent": {"prompt": prompt}, "turn": {"turn_timeout": 12}}}
r = httpx.patch(f"{API}/agents/{AID}", headers=H, json=patch, timeout=30)
print(r.status_code, r.text[:200])
r.raise_for_status()
check = httpx.get(f"{API}/agents/{AID}", headers=H, timeout=30).json()["conversation_config"]
print("turn_timeout:", check["turn"]["turn_timeout"], "| tools kept:", len(check["agent"]["prompt"].get("tool_ids") or []),
      "| prompt has waiting rules:", "Never ask" in check["agent"]["prompt"]["prompt"])
