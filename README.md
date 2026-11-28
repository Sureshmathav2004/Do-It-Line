# Do-It Line

**Get online council tasks done with one call.** You say what you need, and an AI computer-use agent does it on the real website, checks its own work, and tells you the result.

*Computer Use Agents Hackathon, London, 28 Nov 2026.*

## The problem
About 8 million UK adults lack basic digital skills, 2.2 million are offline, and over 2 million live with sight loss. Councils and GP practices are now online-first, so people who can't use websites get left behind, or depend on family for every form. Sources are in [docs/research.md](docs/research.md).

## What it does
1. **Talk:** an ElevenLabs voice agent takes the request, for example "My bin wasn't collected", and confirms the details.
2. **Do:** an **H computer-use agent** (`h/web-surfer-flash`) opens the council website, navigates the menus and fills in the form.
3. **Ask:** if the form asks something the agent doesn't know ("Was your bin out by 7am?"), it stops and the voice agent asks the caller, then the H agent continues.
4. **Check:** a second, independent H agent looks up the reference on the council's tracking page. The caller only hears "done" once it is verified.
5. **Learn:** the route that worked is saved as site memory. The next run goes straight to the right page, and the dashboard shows the agent time for the first visit against a remembered visit.
6. **Hand off:** anything the agent can't finish goes to a volunteer queue, so a human calls back.

## Demo
- `/call`: voice widget (ElevenLabs)
- `/elmfield`: **Elmfield Council, a fictional council website** built for the demo, so no real reports are filed
- `/dashboard`: live tasks, the questions asked, verification status, agent time, and links to the H live view
- `/volunteers`: the handoff queue

## Real councils (bin-day lookup)
"When are my bins collected?" works on **real council websites** for Newham and the 13 inner London councils. The caller's postcode is matched to its council with [postcodes.io](https://postcodes.io) (free ONS data, exact even where a postcode district crosses a borough border), and the H agent uses that council's public lookup. It never signs in or submits anything. Reports (missed bin, pothole and the rest) always go to Elmfield, because on a real council they would file real reports.

| Council | Lookup | Tested end to end |
| --- | --- | --- |
| Newham | postcode | yes (41 s from memory) |
| Lambeth | postcode | yes |
| Kensington and Chelsea | **street name** | yes |
| Westminster | **street name** | yes |
| Camden, Greenwich, Hackney, Hammersmith and Fulham, Islington, Lewisham, Southwark, Tower Hamlets, Wandsworth | postcode | lookup found and used by the agent; a full result needs a residential address |
| City of London | none online (days set per estate) | the call goes straight to a volunteer |

Each lookup page was found by H's agent itself, starting from the council's home page (`scripts/discover_councils.py`, results in `scripts/councils_found.json`). Councils live in `councils.py`; adding one is one line. Any other postcode (including the demo EL1 2AB) uses Elmfield.

## Architecture
```
Caller ⇄ ElevenLabs Agent ──webhook tools──> FastAPI (start_task / check_task / answer_task)
                                                  │
                     site memory (routes) ◄──────┤
                                                  ├─> H Doer session ──> council website (form)
                                                  │        └─ NEEDS_INPUT → ask caller → resume
                                                  ├─> H Checker session ──> /track page → VERIFIED
                                                  └─> volunteer queue on failure
```
H agents reply in a strict format (`REFERENCE:`, `NEEDS_INPUT:`, `PATH:`, `VERIFIED:`), which the backend parses. Anything unexpected counts as a failure, so the system never reports "done" without proof.

## Sponsor technology
- **H Company Agents API**: the Doer and Checker browser agents, with live-view links
- **ElevenLabs Agents**: the voice conversation and 3 webhook tools (created by `scripts/setup_elevenlabs.py`)
- Site memory: SQLite for now; Cognee is designed in (`.claude/skills/cognee-site-memory`) but needs an LLM key

## Run it
```bash
pip install fastapi "uvicorn[standard]" jinja2 python-multipart httpx hai-agents
cp .env.example .env            # add HAI_API_KEY, ELEVENLABS_API_KEY
uvicorn app:app --port 8000
cloudflared tunnel --url http://localhost:8000    # put the URL in PUBLIC_URL, restart uvicorn
python scripts/setup_elevenlabs.py               # creates the voice agent and tools, writes ELEVENLABS_AGENT_ID
# open {PUBLIC_URL}/call
```

## Safety
The agent confirms details before submitting, never asks for passwords or payment details, and directs emergencies to 999, 111 or the gas emergency line. Elmfield is clearly labelled as a demo council.

## What's next
GP online request forms, repeat prescriptions, more languages, real phone numbers, Cognee memory, and any council website.
