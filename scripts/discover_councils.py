"""Let H's agent find each council's public bin-collection-day lookup, starting from the council home page.
It enters a public building's postcode (the town hall), never signs in and never picks a resident's address.
Usage: python scripts/discover_councils.py [council name ...]     (default: all below; 3 at a time)
Writes the results to scripts/councils_found.json
"""
import json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1)
        if v.strip():
            os.environ.setdefault(k.strip(), v.strip())
import h_runner as H  # noqa: E402

# council -> (home page, town hall postcode used only for testing)
COUNCILS = {
    "Camden": ("https://www.camden.gov.uk", "N1C 4AG"),
    "Greenwich": ("https://www.royalgreenwich.gov.uk", "SE18 6HQ"),
    "Hackney": ("https://hackney.gov.uk", "E8 1EA"),
    "Hammersmith and Fulham": ("https://www.lbhf.gov.uk", "W6 9JU"),
    "Islington": ("https://www.islington.gov.uk", "N1 2UD"),
    "Kensington and Chelsea": ("https://www.rbkc.gov.uk", "W8 7NX"),
    "Lambeth": ("https://www.lambeth.gov.uk", "SW2 1RW"),
    "Lewisham": ("https://lewisham.gov.uk", "SE6 4RU"),
    "Southwark": ("https://www.southwark.gov.uk", "SE1 2QH"),
    "Tower Hamlets": ("https://www.towerhamlets.gov.uk", "E1 1BJ"),
    "Wandsworth": ("https://www.wandsworth.gov.uk", "SW18 2PU"),
    "Westminster": ("https://www.westminster.gov.uk", "SW1E 6QP"),
    "City of London": ("https://www.cityoflondon.gov.uk", "EC2V 7HH"),
}

PROMPT = ("Go to {home} . Find the page where residents check their bin (rubbish and recycling) collection day by postcode. "
          "Accept or reject cookies if asked. Never sign in or create an account. Type the postcode {pc} into the lookup and search. "
          "If a list of addresses appears, do NOT choose any address: just note that the list appeared. "
          "Then reply with exactly four lines:\n"
          "LOOKUP: OK (a public postcode lookup exists) or SIGN_IN (it needs an account) or NOT_FOUND\n"
          "URL: <the full web address of the page where you typed the postcode>\n"
          "PATH: <the link texts you clicked from the home page, joined by ' > '>\n"
          "SHOWS: <what appeared after searching, in a few words, e.g. 'list of addresses' or 'no addresses found'>")


def field(ans, key):
    m = re.search(rf"{key}:\s*(.+)", ans or "")
    return m.group(1).strip() if m else ""


def discover(name):
    home, pc = COUNCILS[name]
    t0 = time.time()
    try:
        s = H.start(PROMPT.format(home=home, pc=pc))
        full = H.wait(s["id"], max_seconds=300)
        ans = H.answer_of(full)
    except Exception as e:  # noqa: BLE001
        ans = f"ERROR: {e}"
    r = {"council": name, "home": home, "lookup": field(ans, "LOOKUP"), "url": field(ans, "URL"),
         "path": field(ans, "PATH"), "shows": field(ans, "SHOWS"), "seconds": round(time.time() - t0),
         "raw": (ans or "")[:400]}
    print(f"{name:24} {r['lookup'] or '?':9} {r['seconds']:>4}s  {r['url']}", flush=True)
    return r


if __name__ == "__main__":
    names = sys.argv[1:] or list(COUNCILS)
    with ThreadPoolExecutor(max_workers=3) as pool:  # H free tier: 3 concurrent sessions
        results = list(pool.map(discover, names))
    out = ROOT / "scripts" / "councils_found.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    old.update({r["council"]: r for r in results})
    out.write_text(json.dumps(old, indent=2), encoding="utf-8")
    print("saved", out)
