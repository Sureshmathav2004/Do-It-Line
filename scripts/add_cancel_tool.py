"""Create the cancel_task webhook tool, attach it to the agent and add the cancel rule to its prompt (idempotent)."""
import os, sys
from pathlib import Path
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from setup_elevenlabs import TOOLS, URL  # noqa: E402  (loads .env)

API = "https://api.elevenlabs.io/v1/convai"
H = {"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"}
AID = os.environ["ELEVENLABS_AGENT_ID"]
RULE = """
Cancelling:
- If the caller says cancel, stop, never mind, or that they've changed their mind while a task is running, call cancel_task straight away and tell them what it says.
- If cancel_task says the form was already submitted, explain that honestly and give the reference.
"""

agent = httpx.get(f"{API}/agents/{AID}", headers=H, timeout=30).json()
prompt = agent["conversation_config"]["agent"]["prompt"]
prompt.pop("tools", None)
ids = prompt.get("tool_ids") or []
names = [httpx.get(f"{API}/tools/{i}", headers=H, timeout=30).json()["tool_config"]["name"] for i in ids]
if "cancel_task" not in names:
    name, desc, props, req = next(t for t in TOOLS if t[0] == "cancel_task")
    cfg = {"tool_config": {"type": "webhook", "name": name, "description": desc,
                           "api_schema": {"url": f"{URL}/tools/{name}", "method": "POST",
                                          "request_body_schema": {"type": "object", "properties": props, "required": req}}}}
    r = httpx.post(f"{API}/tools", headers=H, json=cfg, timeout=30)
    r.raise_for_status()
    ids.append(r.json()["id"])
    print("created cancel_task tool")
prompt["tool_ids"] = ids
if "Cancelling:" not in prompt["prompt"]:
    marker = "\nLanguages:"
    i = prompt["prompt"].find(marker)
    prompt["prompt"] = prompt["prompt"] + RULE if i < 0 else prompt["prompt"][:i] + RULE + prompt["prompt"][i:]
r = httpx.patch(f"{API}/agents/{AID}", headers=H, json={"conversation_config": {"agent": {"prompt": prompt}}}, timeout=30)
print(r.status_code, "" if r.is_success else r.text[:400])
chk = httpx.get(f"{API}/agents/{AID}", headers=H, timeout=30).json()["conversation_config"]["agent"]["prompt"]
print("tools:", len(chk["tool_ids"]), "| cancel rule:", "Cancelling:" in chk["prompt"], "| languages kept:", "Languages:" in chk["prompt"])
