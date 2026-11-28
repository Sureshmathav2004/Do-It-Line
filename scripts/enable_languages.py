"""Let callers speak their own language: language detection + presets; tools always get English values.
Usage: python scripts/enable_languages.py
"""
import os, sys
from pathlib import Path
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from setup_elevenlabs import ENV  # noqa: E402,F401  (loads .env)

API = "https://api.elevenlabs.io/v1/convai"
H = {"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"}
AID = os.environ["ELEVENLABS_AGENT_ID"]

LANGS = {  # code: first message in that language
    "hi": "नमस्ते, यह डू-इट लाइन है। आज मैं आपके लिए क्या कर सकती हूँ?",
    "bn": "নমস্কার, এটা ডু-ইট লাইন। আজ আপনার জন্য কী করে দিতে পারি?",
    "ur": "السلام علیکم، یہ ڈو اِٹ لائن ہے۔ آج میں آپ کے لیے کیا کر سکتی ہوں؟",
    "pl": "Dzień dobry, tu Do-It Line. W czym mogę dziś pomóc?",
    "pa": "ਸਤ ਸ੍ਰੀ ਅਕਾਲ, ਇਹ ਡੂ-ਇਟ ਲਾਈਨ ਹੈ। ਅੱਜ ਮੈਂ ਤੁਹਾਡੀ ਕੀ ਮਦਦ ਕਰ ਸਕਦੀ ਹਾਂ?",
    "ar": "مرحباً، هذا خط دو-إت. كيف يمكنني مساعدتك اليوم؟",
}

RULES = """
Languages:
- If the caller speaks another language, switch to it (use the language_detection tool) and keep speaking that language for the rest of the call.
- The council website is in English. Whatever language you speak, ALWAYS send tool parameters in English:
  postcodes and street names exactly as given, descriptions and items translated into English, and for answer_task translate the caller's answer into plain English (for example "Yes", "No", "Completely out", "Thursday 3 December").
- Translate questions and results from the tools into the caller's language before saying them. Read reference numbers character by character.
"""

agent = httpx.get(f"{API}/agents/{AID}", headers=H, timeout=30).json()
cc = agent["conversation_config"]
prompt = cc["agent"]["prompt"]
prompt.pop("tools", None)
if "Languages:" not in prompt["prompt"]:
    prompt["prompt"] += RULES
prompt.setdefault("built_in_tools", {})["language_detection"] = {
    "type": "system", "name": "language_detection",
    "description": "Switch language when the caller speaks, or asks to speak, a language other than English.",
    "params": {"system_tool_type": "language_detection"}}
presets = {code: {"overrides": {"agent": {"first_message": msg, "language": code}}} for code, msg in LANGS.items()}
r = httpx.patch(f"{API}/agents/{AID}", headers=H, timeout=30,
                json={"conversation_config": {"agent": {"prompt": prompt}, "language_presets": presets}})
print(r.status_code, "" if r.is_success else r.text[:600])
r.raise_for_status()
chk = httpx.get(f"{API}/agents/{AID}", headers=H, timeout=30).json()["conversation_config"]
print("languages:", sorted((chk.get("language_presets") or {}).keys()),
      "| detection on:", bool(chk["agent"]["prompt"]["built_in_tools"].get("language_detection")),
      "| rules in prompt:", "Languages:" in chk["agent"]["prompt"]["prompt"],
      "| tools kept:", len(chk["agent"]["prompt"].get("tool_ids") or []))
