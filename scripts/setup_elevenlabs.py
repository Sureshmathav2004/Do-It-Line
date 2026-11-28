"""Create (or recreate) the Do-It Line ElevenLabs agent and its 3 webhook tools.
Usage: python scripts/setup_elevenlabs.py      -> prints the agent ID and writes it into .env
Re-run whenever PUBLIC_URL changes (tunnel restarted).
"""
import json, os, re, sys
from pathlib import Path
import httpx

ENV = Path(__file__).resolve().parent.parent / ".env"
for line in ENV.read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1)
        if v.strip():
            os.environ.setdefault(k.strip(), v.strip())

API = "https://api.elevenlabs.io/v1/convai"
H = {"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"}
URL = os.environ["PUBLIC_URL"].rstrip("/")


def prop(desc):
    return {"type": "string", "description": desc}


TOOLS = [
    ("start_task", "Start a council task on the website for the caller. Call only after the caller confirmed the details.",
     {"task_type": prop("One of: 'bin_day' (find bin collection days), 'missed_bin' (report a missed bin collection), "
                        "'pothole' (report a pothole), 'street_light' (report a broken street light), "
                        "'fly_tipping' (report rubbish dumped in the street), 'bulky_waste' (book a collection of large items like a sofa or fridge)."),
      "postcode": prop("The postcode, e.g. EL1 2AB"),
      "house_number": prop("House number or name (for bin_day, missed_bin, bulky_waste)"),
      "street": prop("Street name (for bin_day, pothole, street_light, fly_tipping)"),
      "description": prop("Short description of where exactly the problem is or what it is (for pothole, street_light, fly_tipping)"),
      "items": prop("The items to collect, e.g. 'one sofa and a fridge' (for bulky_waste)"),
      "bin_type": prop("For missed_bin only: General waste, Recycling or Garden waste"),
      "caller_name": prop("The caller's first name, if given")},
     ["task_type", "postcode"]),
    ("check_task", "Check progress of a running task. Call about every 10 seconds until status is done, failed or needs_input.",
     {"task_id": prop("The task_id returned by start_task")}, ["task_id"]),
    ("answer_task", "Send the caller's answer to a question the website asked (when check_task returned needs_input).",
     {"task_id": prop("The task_id returned by start_task"), "answer": prop("The caller's answer, e.g. Yes or No")},
     ["task_id", "answer"]),
    ("cancel_task", "Stop a running task when the caller says cancel, stop, never mind or changes their mind.",
     {"task_id": prop("The task_id returned by start_task")}, ["task_id"]),
]

PROMPT = """You are Do-It Line, a kind, patient assistant who gets council tasks done online for people who can't easily use websites.
Supported tasks (task_type):
- bin_day: when are my bins collected. Ask postcode, house number and street name.
- missed_bin: my bin wasn't collected. Ask postcode, house number, bin type (General waste, Recycling or Garden waste).
- pothole: report a pothole. Ask street, postcode, and where exactly it is.
- street_light: report a broken street light. Ask street, postcode, and which light (e.g. outside number 12).
- fly_tipping: report rubbish dumped in the street. Ask street, postcode, and what has been dumped.
- bulky_waste: book a collection of large items (sofa, fridge, mattress). Ask postcode, house number, and the items.
If they ask for something else, say you can't do that yet and offer to pass it to a volunteer.
1. Find out which task they need and collect the details listed for it.
2. Read the details back and get a clear yes before calling start_task.
3. Tell them you're doing it now on the council website. Then call check_task about every 10 seconds, saying a short reassuring line in between (e.g. "Still working on it, the website is loading").
4. If check_task returns status needs_input, ask the caller the question in plain words, then call answer_task with their answer, and keep checking.
5. When status is done, tell them the result. For a reference number, read it slowly, character by character, and offer to repeat it.
6. If status is failed, say you couldn't finish it and a volunteer will call them back.
Never ask for passwords, bank or card details. For emergencies tell them to call 999, or 111 for urgent health issues. For a gas smell, tell them to call 0800 111 999 now.
Use short, simple sentences."""


def main():
    ids = []
    for name, desc, props, req in TOOLS:
        cfg = {"tool_config": {"type": "webhook", "name": name, "description": desc,
                               "api_schema": {"url": f"{URL}/tools/{name}", "method": "POST",
                                              "request_body_schema": {"type": "object", "properties": props, "required": req}}}}
        r = httpx.post(f"{API}/tools", headers=H, json=cfg, timeout=30)
        print(name, r.status_code, r.text[:300])
        r.raise_for_status()
        ids.append(r.json()["id"])
    agent = {"name": "Do-It Line",
             "conversation_config": {"agent": {"first_message": "Hello, this is Do-It Line. What can I get done for you today?",
                                               "language": "en",
                                               "prompt": {"prompt": PROMPT, "tool_ids": ids}}}}
    r = httpx.post(f"{API}/agents/create", headers=H, json=agent, timeout=30)
    print("agent", r.status_code, r.text[:300])
    r.raise_for_status()
    aid = r.json()["agent_id"]
    text = ENV.read_text(encoding="utf-8")
    text = re.sub(r"^ELEVENLABS_AGENT_ID=.*$", f"ELEVENLABS_AGENT_ID={aid}", text, flags=re.M)
    ENV.write_text(text, encoding="utf-8")
    print("AGENT_ID", aid)


if __name__ == "__main__":
    main()
