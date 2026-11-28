"""Run one H session with a prompt and print progress, the answer and timing.
Usage: python scripts/try_h.py "<prompt>"
"""
import os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
for line in (Path(__file__).resolve().parent.parent / ".env").read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1)
        if v.strip():
            os.environ.setdefault(k.strip(), v.strip())
import h_runner as H

s = H.start(sys.argv[1])
print("live view:", s.get("agent_view_url"), flush=True)
full = H.wait(s["id"], max_seconds=420, on_tick=lambda st: print(" ", st, flush=True))
print("status:", full.get("status"))
print("answer:", H.answer_of(full))
print("seconds:", full["_seconds"])
