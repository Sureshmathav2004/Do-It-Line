"""Do-It Line: voice-requested council tasks done by H computer-use agents.

Run:  uvicorn app:app --port 8000      (and: bin/cloudflared.exe tunnel --url http://localhost:8000)
"""
import json, os, random, threading, time, uuid, html, logging
from pathlib import Path

for line in Path(__file__).with_name(".env").read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1)
        if v.strip():
            os.environ.setdefault(k.strip(), v.strip())

from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
import db, memory, councils, h_runner as H

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("doit")
db.init()
app = FastAPI(title="Do-It Line")
SITE = "elmfield"


def real_council(t, d):
    """The real council for this task (see councils.py), or None for Elmfield. Only the bin-day lookup goes to
    real websites (reporting forms there would file real reports)."""
    if t["type"] != "bin_day":
        return None
    return councils.council_for(d.get("postcode"))


def site_of(t, d):
    rc = real_council(t, d)
    return rc["key"] if rc else SITE


def base_url() -> str:
    return os.environ.get("PUBLIC_URL", "http://localhost:8000").rstrip("/")


# ---------------------------------------------------------------- page shell
CSS = """body{font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:860px;margin:0 auto;padding:16px;font-size:18px;line-height:1.5;color:#1b1b1b;background:#fff}
header{background:#1f4e79;color:#fff;padding:14px 18px;border-radius:8px;margin-bottom:18px}header a{color:#fff}
.demo{background:#fff3cd;border:1px solid #e0c36a;padding:6px 10px;border-radius:6px;font-size:14px}
nav a{display:inline-block;margin:6px 12px 6px 0}label{display:block;margin-top:12px;font-weight:600}
input,select{font-size:18px;padding:8px;width:100%;max-width:360px}button{margin-top:16px;font-size:18px;padding:10px 18px;background:#1f4e79;color:#fff;border:0;border-radius:6px;cursor:pointer}
table{border-collapse:collapse;width:100%;font-size:14px}td,th{border:1px solid #ccd;padding:6px;text-align:left;vertical-align:top}th{background:#eef2f7}
.ok{color:#1a7f37;font-weight:600}.bad{color:#b42318;font-weight:600}.box{border:2px solid #1f4e79;border-radius:8px;padding:12px;margin:12px 0}"""


def page(title: str, body: str, council: bool = False, refresh: int = 0) -> HTMLResponse:
    head = (f"<header><b>Elmfield Council</b> &nbsp;<span class='demo'>Demo council for a hackathon. Not a real council.</span></header>"
            if council else "<header><b>Do-It Line</b> &nbsp;<a href='/call'>Call</a> · <a href='/dashboard'>Dashboard</a> · <a href='/volunteers'>Volunteer queue</a></header>")
    meta = f"<meta http-equiv='refresh' content='{refresh}'>" if refresh else ""
    return HTMLResponse(f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>{meta}<title>{html.escape(title)}</title><style>{CSS}</style></head><body>{head}{body}</body></html>")


# ---------------------------------------------------------------- live progress: what page is the agent on?
STEPS = [  # (method, path prefix, what to tell the caller), most specific first
    ("POST", "/elmfield/bins/missed/submit", "submitting your report now"),
    ("POST", "/elmfield/bins/missed/step2", "on the second page of the form"),
    ("GET", "/elmfield/bins/missed", "on the missed collection form, filling in your details"),
    ("POST", "/elmfield/bins/day", "reading your collection days"),
    ("GET", "/elmfield/bins/day", "on the collection day page, typing in your postcode"),
    ("GET", "/elmfield/bins", "on the Bins and recycling page"),
    ("", "/elmfield/track", "double-checking your report on the council's tracking page"),
    ("GET", "/elmfield/environment/waste", "on the Rubbish, waste and recycling page"),
    ("GET", "/elmfield/environment", "in the Environment and waste section"),
    ("GET", "/elmfield/report-it", "checking the council's Report it section"),
    ("GET", "/elmfield/", "looking through the council's menus"),
    ("GET", "/elmfield", "on the council's home page"),
]


def is_form(p):
    return p in ("/elmfield/bins/missed", "/elmfield/bins/day") or (p.startswith("/elmfield/form/") and p.count("/") == 3)


@app.middleware("http")
async def track_progress(request: Request, call_next):
    p, m = request.url.path, request.method
    tagged = request.query_params.get("t")
    if p.startswith("/elmfield"):
        now = time.time()
        tid = tagged or request.cookies.get("doit_task")
        with db.conn() as c:  # which task is this browser working for? (fallback: the latest running one)
            t = (c.execute("SELECT id, arrived_at, nav_seconds, step, status FROM tasks WHERE id=?", (tid,)).fetchone() if tid else None) or \
                c.execute("SELECT id, arrived_at, nav_seconds, step, status FROM tasks WHERE status='working' ORDER BY started_at DESC LIMIT 1").fetchone()
            if t and t["status"] == "working":
                # navigation timing: first arrival on the site -> first arrival on the task's form
                if t["arrived_at"] is None:  # landing straight on the form (remembered URL) = no navigation needed
                    direct = m == "GET" and is_form(p)
                    c.execute("UPDATE tasks SET arrived_at=?, nav_seconds=? WHERE id=?", (now, 0.0 if direct else None, t["id"]))
                elif m == "GET" and is_form(p) and t["nav_seconds"] is None:
                    c.execute("UPDATE tasks SET nav_seconds=? WHERE id=?", (round(now - t["arrived_at"], 1), t["id"]))
                steps = STEPS
                if p.startswith("/elmfield/form/"):
                    steps = [("", p, "submitting the form now" if p.endswith("/submit") else
                              "on the second page of the form" if p.endswith("/step2") else "on the online form, filling in the details")]
                for meth, prefix, say in steps:
                    if (not meth or meth == m) and (p == prefix or p.startswith(prefix)):
                        if t["step"] != say:
                            c.execute("UPDATE tasks SET step=? WHERE id=?", (say, t["id"]))
                            c.execute("INSERT INTO events VALUES (?,?,?,?)", (t["id"], now, "web", say[0].upper() + say[1:]))
                        break
    response = await call_next(request)
    if tagged and p.startswith("/elmfield"):
        response.set_cookie("doit_task", tagged, samesite="lax")
    return response


# ---------------------------------------------------------------- Elmfield (fictional council site)
@app.get("/elmfield", response_class=HTMLResponse)
def elm_home():
    return page("Elmfield Council", """<h1>Welcome to Elmfield Council</h1><p>Find a service:</p><nav>
<a href='/elmfield/council-tax'>Council tax</a><a href='/elmfield/benefits'>Benefits and support</a><a href='/elmfield/parking'>Parking</a>
<a href='/elmfield/roads'>Roads and transport</a><a href='/elmfield/planning'>Planning and building control</a><a href='/elmfield/housing'>Housing</a>
<a href='/elmfield/libraries'>Libraries</a><a href='/elmfield/leisure'>Leisure and culture</a><a href='/elmfield/registrars'>Births, deaths and marriages</a>
<a href='/elmfield/business'>Business and licensing</a><a href='/elmfield/environment'>Environment and waste</a><a href='/elmfield/report-it'>Report it</a>
<a href='/elmfield/jobs'>Jobs</a><a href='/elmfield/contact'>Contact us</a></nav>""", council=True)


def links(title, items):
    lis = "".join(f"<li><a href='{u}'>{t}</a></li>" for t, u in items)
    return page(title, f"<h1>{title}</h1><ul>{lis}</ul>", council=True)


@app.get("/elmfield/environment/waste", response_class=HTMLResponse)
def elm_waste():
    return links("Rubbish, waste and recycling", [("Household waste recycling centre", "/elmfield/recycling-centre"),
                 ("Clinical waste", "/elmfield/clinical-waste"), ("Commercial waste", "/elmfield/commercial-waste"),
                 ("Bins and recycling", "/elmfield/bins")])


@app.get("/elmfield/{section}", response_class=HTMLResponse)
def elm_section(section: str):
    if section == "environment":
        return links("Environment and waste", [("Air quality", "/elmfield/air-quality"), ("Noise complaints", "/elmfield/noise"),
                     ("Pest control", "/elmfield/pest-control"), ("Street cleaning", "/elmfield/street-cleaning"),
                     ("Rubbish, waste and recycling", "/elmfield/environment/waste")])
    if section == "report-it":
        return links("Report it", [("Pothole", "/elmfield/form/pothole"), ("Broken street light", "/elmfield/form/street_light"),
                     ("Fly-tipping", "/elmfield/form/fly_tipping"), ("Graffiti", "/elmfield/graffiti")])
    if section == "bins":
        return links("Bins and recycling", [("Order a new or replacement bin", "/elmfield/new-bin"),
                     ("Garden waste subscription", "/elmfield/garden-waste"), ("Find your bin collection day", "/elmfield/bins/day"),
                     ("Report a missed collection", "/elmfield/bins/missed"), ("Book a bulky waste collection", "/elmfield/form/bulky_waste")])
    if section == "track":
        return page("Track a report", """<h1>Track a report</h1><form method='post' action='/elmfield/track'>
<label for='reference'>Reference number</label><input id='reference' name='reference' required><button>Check status</button></form>""", council=True)
    return page(section.title(), f"<h1>{html.escape(section.replace('-', ' ').title())}</h1><p>This service is not available online yet. <a href='/elmfield'>Back to home</a></p>", council=True)


@app.post("/elmfield/track", response_class=HTMLResponse)
def elm_track(reference: str = Form(...)):
    with db.conn() as c:
        ref_ = reference.strip().upper()
        r = c.execute("SELECT * FROM reports WHERE reference=?", (ref_,)).fetchone()
        cs = c.execute("SELECT * FROM cases WHERE reference=?", (ref_,)).fetchone()
    if r:
        msg = f"<p id='status'>Status: <b>Received</b>. Missed {html.escape(r['bin_type'])} collection at {html.escape(r['house_number'])}, {html.escape(r['postcode'])}. We will collect within 2 working days.</p>"
    elif cs:
        msg = f"<p id='status'>Status: <b>Received</b>. {html.escape(cs['summary'])}</p>"
    else:
        msg = "<p id='status'>Reference not found.</p>"
    return page("Report status", f"<h1>Report status</h1>{msg}<p><a href='/elmfield/track'>Check another</a></p>", council=True)


@app.get("/elmfield/bins/day", response_class=HTMLResponse)
def elm_day_form():
    return page("Bin collection day", """<h1>Find your bin collection day</h1><form method='post'>
<label for='postcode'>Postcode</label><input id='postcode' name='postcode' required>
<label for='house'>House number</label><input id='house' name='house_number' required><button>Find my collection days</button></form>""", council=True)


@app.post("/elmfield/bins/day", response_class=HTMLResponse)
def elm_day(postcode: str = Form(...), house_number: str = Form(...)):
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    d = days[sum(map(ord, postcode.upper().replace(" ", ""))) % 5]
    return page("Your collection days", f"""<h1>Collection days for {html.escape(house_number)}, {html.escape(postcode.upper())}</h1>
<ul><li>General waste: every {d}</li><li>Recycling: every other {d}</li><li>Garden waste: first {d} of the month</li></ul>""", council=True)


def next_days(names=("Tuesday", "Thursday", "Saturday")):
    import datetime as dt
    out, d = [], dt.date.today()
    while len(out) < 3:
        d += dt.timedelta(days=1)
        if d.strftime("%A") in names:
            out.append(f"{d.strftime('%A')} {d.day} {d.strftime('%B')}")
    return out


FORMS = {  # key: title, fields (name, label), question (name, text, options), reference prefix, summary template
    "pothole": ("Report a pothole", [("street", "Street name"), ("postcode", "Postcode"), ("description", "Where exactly is it?")],
                ("deep", "Is the pothole deeper than 4cm (about the height of a matchbox)?", ["Yes", "No"]), "POT",
                "Pothole on {street}, {postcode}. Deeper than 4cm: {deep}. An inspector will visit within 5 working days."),
    "street_light": ("Report a broken street light", [("street", "Street name"), ("postcode", "Postcode"), ("description", "Which light? (e.g. outside number 12)")],
                     ("fault", "Is the light completely out, or flickering?", ["Completely out", "Flickering", "On during the day"]), "SL",
                     "Street light fault on {street}, {postcode} ({fault}). Repair within 7 working days."),
    "fly_tipping": ("Report fly-tipping", [("street", "Street name"), ("postcode", "Postcode"), ("description", "What has been dumped?")],
                    ("hazard", "Does it include anything hazardous, such as asbestos, chemicals or needles?", ["Yes", "No", "Not sure"]), "FT",
                    "Fly-tipping on {street}, {postcode}. Hazardous: {hazard}. Clearance within 3 working days."),
    "bulky_waste": ("Book a bulky waste collection", [("postcode", "Postcode"), ("house_number", "House number"), ("items", "What items need collecting?")],
                    ("date", "Which collection date suits you?", None), "BW",
                    "Bulky waste collection of {items} from {house_number}, {postcode} on {date}."),
}


@app.get("/elmfield/form/{key}", response_class=HTMLResponse)
def form1(key: str):
    title, fields, q, _, _ = FORMS[key]
    inputs = "".join(f"<label for='{n}'>{l}</label><input id='{n}' name='{n}' required>" for n, l in fields)
    return page(title, f"<h1>{title}</h1><p>Step 1 of 2</p><form method='post' action='/elmfield/form/{key}/step2'>{inputs}<button>Continue</button></form>", council=True)


@app.post("/elmfield/form/{key}/step2", response_class=HTMLResponse)
async def form2(key: str, request: Request):
    title, fields, (qn, qt, opts), _, _ = FORMS[key]
    f = dict(await request.form())
    hid = "".join(f"<input type='hidden' name='{n}' value='{html.escape(f.get(n, ''))}'>" for n, _ in fields)
    radios = "".join(f"<label><input type='radio' name='{qn}' value='{html.escape(o)}' required style='width:auto'> {o}</label>" for o in (opts or next_days()))
    return page(title, f"<h1>{title}</h1><p>Step 2 of 2</p><form method='post' action='/elmfield/form/{key}/submit'>{hid}"
                       f"<fieldset><legend><b>{qt}</b></legend>{radios}</fieldset><button>Submit</button></form>", council=True)


@app.post("/elmfield/form/{key}/submit", response_class=HTMLResponse)
async def form3(key: str, request: Request):
    title, fields, (qn, _, _), prefix, tmpl = FORMS[key]
    f = {k: str(v) for k, v in (await request.form()).items()}
    ref = f"{prefix}-{random.randint(10000, 99999)}"
    summary = tmpl.format(**{n: f.get(n, "") for n, _ in fields}, **{qn: f.get(qn, "")})
    with db.conn() as c:
        c.execute("INSERT INTO cases VALUES (?,?,?,?)", (ref, key, summary, time.time()))
    return page("Received", f"<h1>Thank you. We have received your request.</h1><p id='reference'>Your reference is <b>{ref}</b></p><p>{html.escape(summary)}</p>", council=True)


BIN_OPTS = "<option>General waste</option><option>Recycling</option><option>Garden waste</option>"


@app.get("/elmfield/bins/missed", response_class=HTMLResponse)
def elm_missed():
    return page("Report a missed collection", f"""<h1>Report a missed collection</h1><p>Step 1 of 2</p><form method='post' action='/elmfield/bins/missed/step2'>
<label for='postcode'>Postcode</label><input id='postcode' name='postcode' required>
<label for='house'>House number</label><input id='house' name='house_number' required>
<label for='bin'>Bin type</label><select id='bin' name='bin_type'>{BIN_OPTS}</select><button>Continue</button></form>""", council=True)


@app.post("/elmfield/bins/missed/step2", response_class=HTMLResponse)
def elm_missed2(postcode: str = Form(...), house_number: str = Form(...), bin_type: str = Form(...)):
    hid = "".join(f"<input type='hidden' name='{k}' value='{html.escape(v)}'>" for k, v in
                  (("postcode", postcode), ("house_number", house_number), ("bin_type", bin_type)))
    return page("Report a missed collection", f"""<h1>Report a missed collection</h1><p>Step 2 of 2</p><form method='post' action='/elmfield/bins/missed/submit'>{hid}
<fieldset><legend><b>Was your bin out by 7am on collection day?</b></legend>
<label><input type='radio' name='out_by_7am' value='Yes' required style='width:auto'> Yes</label>
<label><input type='radio' name='out_by_7am' value='No' style='width:auto'> No</label></fieldset><button>Submit report</button></form>""", council=True)


@app.post("/elmfield/bins/missed/submit", response_class=HTMLResponse)
def elm_missed_submit(postcode: str = Form(...), house_number: str = Form(...), bin_type: str = Form(...), out_by_7am: str = Form(...)):
    if out_by_7am == "No":
        return page("Report not accepted", "<h1>We can't accept this report</h1><p>Bins must be out by 7am on collection day.</p>", council=True)
    ref = f"ELM-{random.randint(10000, 99999)}"
    with db.conn() as c:
        c.execute("INSERT INTO reports VALUES (?,?,?,?,?,?)", (ref, postcode.upper(), house_number, bin_type, out_by_7am, time.time()))
    return page("Report received", f"<h1>Thank you. Report received.</h1><p id='reference'>Your reference is <b>{ref}</b></p>", council=True)


# ---------------------------------------------------------------- task worker
class Cancelled(Exception):
    pass


def check_cancel(tid):
    if (get_task(tid) or {"status": ""})["status"] == "cancelled":
        raise Cancelled()


def upd(tid, **kw):
    if "status" in kw or "step" in kw:  # a cancelled task stays cancelled
        cur = get_task(tid)
        if cur and cur["status"] == "cancelled":
            kw = {k: v for k, v in kw.items() if k not in ("status", "step")}
            if not kw:
                return
    with db.conn() as c:
        c.execute(f"UPDATE tasks SET {', '.join(k + '=?' for k in kw)} WHERE id=?", (*kw.values(), tid))


def event(tid, kind, text):
    with db.conn() as c:
        c.execute("INSERT INTO events VALUES (?,?,?,?)", (tid, time.time(), kind, text))


def get_task(tid):
    with db.conn() as c:
        return c.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()


def doer_prompt(t, d, extra="", use_memory=True):
    rc = real_council(t, d)
    route = memory.get_route(site_of(t, d), t["type"]) if use_memory else None
    if route and route[1]:
        page_url = route[1].split('?')[0] if not rc else route[1]
        tag = "" if rc else f"?t={t['id']}"
        hint = f" From memory: the page you need is at {page_url}{tag} . Open that address directly instead of clicking through the menus."
    elif route:
        hint = f" Known route (from memory): {route[0]}. Go there directly."
    else:
        hint = ""
    if t["type"] == "bin_day":
        council = rc["url"] if rc else os.environ.get("COUNCIL_URL") or f"{base_url()}/elmfield?t={t['id']}"
        real = (" This is a real council website: only look things up, never sign in, create an account, or submit anything. "
                "If the address list shows several matches, pick the one for that house number exactly. "
                "If the postcode is not covered or the lookup needs a sign-in, reply NOT_FOUND: <why>.") if rc else ""
        if rc and rc.get("lookup_by") == "street":
            real += (f" This council's lookup searches by street name, not postcode: search for the street "
                     f"'{d.get('street') or 'unknown'}' (postcode {d['postcode']}). If the street is unknown, reply NOT_FOUND: need the street name.")
        return (f"Go to {council}. Find the bin collection days for postcode {d['postcode']}, house number {d['house_number']}."
                f"{real}{hint} Reply only with one line per bin: NEXT: <bin type>: <the schedule exactly as written on the page>. "
                "Copy the wording from the page; do not convert it into calendar dates. "
                "Then a line PATH: <the menu links you clicked, joined by ' > '> and a final line URL: <the full web address of the collection day page where you typed the postcode>."), bool(route)
    goal = GOALS[t["type"]]
    facts = "; ".join(f"{k.replace('_', ' ').title()} = {v}" for k, v in d.items()
                      if k in ("street", "postcode", "house_number", "bin_type", "description", "items") and v)
    if t["type"] == "missed_bin" and not d.get("bin_type"):
        facts += "; Bin Type = General waste"
    return (f"Go to {base_url()}/elmfield?t={t['id']}. Find how to {goal}.{hint} Fill in the form using: {facts}. {extra} "
            "You are acting for a caller on the phone, and you will get follow-up messages in this same conversation. "
            "The ONLY facts you know are the ones listed above. Any other question on the form (yes/no, radio buttons, dates, choices) "
            "is unknown, even if one option seems obvious: never pick an option yourself and never assume 'No'. "
            "Rule 1: when the form asks any question whose answer is not in the facts above, STOP before answering it and reply with exactly one line: "
            "NEEDS_INPUT: <the exact question, followed by the options shown, if any>. "
            "Buttons labelled 'Continue' or 'Next' are not final: press them and keep going. "
            "Rule 2: only on the LAST page, when every question on every page is answered and the remaining button would send the request "
            "(for example 'Submit' or 'Submit report'), do NOT press it yet. STOP and reply with exactly three lines: "
            "CONFIRM: <one plain sentence summarising everything you entered>, "
            "PATH: <the link texts you clicked from the home page to reach the form, joined by ' > '> and "
            "URL: <the full web address of the first page of the form>. "
            "Rule 3: only when a message tells you the caller confirmed, press submit and reply with exactly one line: REFERENCE: <reference number>."), bool(route)


GOALS = {"missed_bin": "report a missed bin collection", "pothole": "report a pothole", "street_light": "report a broken street light",
         "fly_tipping": "report fly-tipping (rubbish dumped in the street)", "bulky_waste": "book a bulky waste collection"}
LABELS = {"bin_day": "Find bin collection day", "missed_bin": "Report a missed bin", "pothole": "Report a pothole",
          "street_light": "Report a broken street light", "fly_tipping": "Report fly-tipping", "bulky_waste": "Book a bulky waste collection"}


STALLED = {}  # task id -> did the last agent run stall (stuck replying) rather than come back empty?


def run_h(tid, prompt, field, keep_alive=0, agent=""):
    check_cancel(tid)
    s = H.start(prompt, keep_alive=keep_alive, agent=agent)
    upd(tid, **{field: s["id"]}, view_url=s.get("agent_view_url"))
    full = H.wait(s["id"], on_nudge=lambda: event(tid, "nudge", "The agent seemed stuck sending its reply, so I nudged it"))
    STALLED[tid] = bool(full.get("_stalled"))
    if full.get("_nudged"):
        log.info("NUDGE %s: %s", field, "worked" if not full.get("_stalled") and H.answer_of(full) else "did not work")
    t = get_task(tid)
    upd(tid, agent_seconds=(t["agent_seconds"] or 0) + full["_seconds"])
    ans = H.answer_of(full)
    log.info("H %s answer: %s", field, ans)
    check_cancel(tid)
    return ans, H.parse(ans)


def continue_h(tid, sid, prev_ans, message):
    """Same agent, same browser: send the caller's reply and wait for its next answer."""
    check_cancel(tid)
    H.send(sid, message)
    full = H.next_turn(sid, prev_ans, on_nudge=lambda: event(tid, "nudge", "The agent seemed stuck sending its reply, so I nudged it"))
    if full.get("_nudged"):
        log.info("NUDGE continue: %s", "worked" if not full.get("_stalled") and H.answer_of(full) != prev_ans else "did not work")
    t = get_task(tid)
    upd(tid, agent_seconds=(t["agent_seconds"] or 0) + full["_seconds"])
    ans = H.answer_of(full)
    log.info("H continue answer: %s", ans)
    check_cancel(tid)
    return ans, H.parse(ans)


def ask_caller(tid, question, wait=300):
    """Put a question to the caller via the voice agent; return their answer (or None)."""
    upd(tid, status="needs_input", step="waiting for caller", question=question, answer=None)
    t0 = time.time()
    while time.time() - t0 < wait:
        time.sleep(1)
        cur = get_task(tid)
        if cur["status"] == "cancelled":
            raise Cancelled()
        if cur["answer"]:
            return cur["answer"]
    return None


YES = ("yes", "yeah", "yep", "sure", "ok", "okay", "go ahead", "please do", "correct", "submit", "send it", "that's right", "do it")


def handoff(tid, why):
    if get_task(tid)["status"] == "cancelled":
        return
    event(tid, "fail", "Passed to a volunteer, who will call back")
    upd(tid, status="failed", step="handed to volunteer", error=why, finished_at=time.time())


def useful(t, p):
    """Did the agent come back with something we can act on?"""
    return bool(p["next"]) if t["type"] == "bin_day" else bool(p.get("needs_input") or p.get("confirm") or p.get("reference"))


def run_task(tid):
    try:
        t = get_task(tid)
        d = json.loads(t["details_json"])
        keep = 0 if t["type"] == "bin_day" else 300
        where = ", ".join(x for x in (d.get("house_number"), d.get("street"), d.get("postcode")) if x)
        event(tid, "start", f"Request: {LABELS.get(t['type'], t['type'])} for {where}")
        rc = real_council(t, d)
        if rc and not rc.get("url"):  # real council with no online lookup: don't send an agent, a volunteer calls back
            event(tid, "info", rc["why"])
            return handoff(tid, rc["why"])
        upd(tid, step="opening the council website")
        prompt, used = doer_prompt(t, d)
        upd(tid, used_route=int(used))
        event(tid, "memory" if used else "info", "Memory: I know this website, going straight to the form" if used
              else "First visit to this website: the agent will explore the menus")
        event(tid, "web", f"H agent is opening the real {rc['name']} website" if rc else "H agent is opening the council website")
        if rc:  # a real site never calls our server, so set the caller-facing step here
            upd(tid, step=f"looking up your address on the {rc['name']} website")
        ans, p = run_h(tid, prompt, "h_doer_session", keep_alive=keep)

        if rc and not useful(t, p) and p.get("not_found"):  # the real council says no: retrying won't change that
            event(tid, "info", f"The {rc['name']} website couldn't find that address")
            return handoff(tid, f"{rc['name']}: {ans[:200]}")

        # Retry 1: the first attempt came back empty-handed -> one fresh agent (and drop the remembered route, it may be stale)
        if not useful(t, p):
            H.close(get_task(tid)["h_doer_session"])
            stuck = STALLED.get(tid, False)
            # stuck while replying = the route was fine, keep memory; came back empty = the route may be stale, drop it
            keep_memory = stuck
            event(tid, "retry", ("First attempt got stuck sending its reply" if stuck else "First attempt didn't finish") +
                  ". Retrying once with a fresh, stronger agent" +
                  (", going straight to the remembered form" if keep_memory and used else ", ignoring the remembered route" if used else ""))
            upd(tid, step="retrying with a fresh agent")
            prompt, _ = doer_prompt(t, d, use_memory=keep_memory)
            ans, p = run_h(tid, prompt, "h_doer_session", keep_alive=keep, agent=H.STRONG_AGENT)
            if not useful(t, p):
                return handoff(tid, f"Two attempts failed. Agent said: {ans[:200]}")

        if t["type"] == "bin_day":
            if p.get("path"):
                memory.save_route(site_of(t, d), "bin_day", p["path"], p.get("url", ""))
            event(tid, "ok", f"Found the collection days on the {rc['name']} website" if rc else "Found the collection days")
            if p.get("path"):
                event(tid, "memory", "Saved this route to memory for next time")
            event(tid, "done", "Done")
            return upd(tid, status="done", step="done", result="; ".join(p["next"]), path=p.get("path"), finished_at=time.time())

        st = {"sid": get_task(tid)["h_doer_session"], "known": [], "confirmed": False}

        def cont(ans_prev, message):
            """Continue the same agent. If that session is lost or comes back empty, restart a fresh agent that
            already knows every answer the caller gave (Retry 2)."""
            try:
                ans2, p2 = continue_h(tid, st["sid"], ans_prev, message)
                if useful(t, p2):
                    return ans2, p2
                why = "came back without a result"
            except Cancelled:
                raise
            except Exception as e:  # e.g. session interrupted, 409/429
                log.warning("continue failed: %s", e)
                why = "lost its browser session"
            H.close(st["sid"])
            event(tid, "retry", f"The agent {why}. Restarting with a fresh agent that already knows your answers")
            upd(tid, step="restarting with a fresh agent that knows your answers")
            facts = " ".join(f"The caller's answer to '{q}' is: {ans_}." for q, ans_ in st["known"])
            if st["confirmed"]:
                facts += " The caller has already confirmed: when the form is complete, press submit straight away and reply REFERENCE: <reference number>."
            ans2, p2 = run_h(tid, doer_prompt(t, d, extra=facts)[0], "h_doer_session", keep_alive=300, agent=H.STRONG_AGENT)
            st["sid"] = get_task(tid)["h_doer_session"]
            return ans2, p2

        for _ in range(6):  # the same agent keeps going: questions, then confirmation, then submit
            if p.get("path"):
                memory.save_route(SITE, t["type"], p["path"], p.get("url", ""))
            if p.get("needs_input"):
                event(tid, "ask", f"Agent paused. Asking you: {p['needs_input']}")
                a_ = ask_caller(tid, p["needs_input"])
                if not a_:
                    H.close(st["sid"])
                    return handoff(tid, "Caller did not answer the question")
                st["known"].append((p["needs_input"], a_))
                upd(tid, status="working", step="continuing in the same browser with your answer")
                event(tid, "web", "H agent continues in the same browser with your answer")
                ans, p = cont(ans, f"The caller's answer to '{p['needs_input']}' is: {a_}. Select it and continue, following the same rules. Remember Rule 2: before the final submit button, stop and reply CONFIRM.")
            elif p.get("confirm"):
                event(tid, "ask", f"Agent filled in the form and is asking you to confirm: {p['confirm']}")
                a_ = ask_caller(tid, f"I've filled in the form: {p['confirm']} Shall I submit it?")
                if not a_:
                    H.close(st["sid"])
                    return handoff(tid, "Caller did not confirm")
                if not any(w in a_.lower() for w in YES):
                    H.close(st["sid"])
                    event(tid, "info", "You chose not to submit. Nothing was sent")
                    event(tid, "done", "Done")
                    return upd(tid, status="done", step="done", result="Not submitted, at the caller's request", finished_at=time.time())
                st["confirmed"] = True
                upd(tid, status="working", step="submitting the form you approved")
                event(tid, "web", "H agent continues in the same browser: you confirmed, submitting now")
                ans, p = cont(ans, "The caller confirmed. Press the final submit button now and reply with exactly one line: REFERENCE: <reference number>.")
            else:
                break
        H.close(st["sid"])

        if not p.get("reference"):
            return handoff(tid, f"No reference returned. Agent said: {ans[:200]}")
        ref = p["reference"].split()[0].strip(".,")
        event(tid, "ok", f"Form submitted. Reference {ref}")
        upd(tid, reference=ref, path=p.get("path"), step="handing over to a second agent to double-check the report")
        check_prompt = (f"Go to {base_url()}/elmfield/track?t={tid}. Enter reference {ref} exactly and check its status. "
                        "Reply only: VERIFIED: <the status text shown> or NOT_FOUND.")
        event(tid, "check", "Second H agent is independently checking the reference")
        cans, cp = run_h(tid, check_prompt, "h_checker_session")
        # Retry 3: the checker can mistype or time out -> check once more before giving up
        if not cp.get("verified") or cp["not_found"]:
            event(tid, "retry", "The check didn't confirm it. Checking once more with a fresh agent")
            cans, cp = run_h(tid, check_prompt, "h_checker_session")
            if not cp.get("verified") or cp["not_found"]:
                return handoff(tid, f"Checker could not verify {ref}: {cans[:200]}")
        if p.get("path"):
            memory.save_route(SITE, t["type"], p["path"], p.get("url", ""))
        event(tid, "ok", f"Verified on the council's tracking page: {cp['verified']}")
        event(tid, "memory", "Saved this route to memory for next time")
        event(tid, "done", "Done")
        upd(tid, status="done", step="done", result=f"{LABELS.get(t['type'], 'Request')} {ref} verified: {cp['verified']}", finished_at=time.time())
    except Cancelled:
        log.info("task %s cancelled by caller", tid)
    except Exception as e:  # never leave the caller hanging
        log.exception("task failed")
        handoff(tid, f"Error: {e}")


# ---------------------------------------------------------------- ElevenLabs webhook tools
async def body_of(req: Request) -> dict:
    try:
        b = await req.json()
    except Exception:
        b = dict(await req.form())
    log.info("tool raw %s %s", req.url.path, b)
    for k in ("parameters", "params", "body"):
        if isinstance(b, dict) and isinstance(b.get(k), dict):
            b = {**b, **b[k]}
    return b


@app.post("/tools/start_task")
async def start_task(req: Request):
    b = await body_of(req)
    ttype = b.get("task_type", "missed_bin")
    if ttype not in LABELS:
        tid = uuid.uuid4().hex[:8]
        with db.conn() as c:
            c.execute("INSERT INTO tasks(id,type,details_json,status,started_at) VALUES (?,?,?,?,?)",
                      (tid, ttype, json.dumps(b), "working", time.time()))
        handoff(tid, f"Unsupported task: {ttype}")
        return {"task_id": tid, "status": "failed", "say": "I can't do that one yet, so I've passed it to a volunteer who will call you back."}
    tid = uuid.uuid4().hex[:8]
    with db.conn() as c:
        c.execute("INSERT INTO tasks(id,type,details_json,status,step,started_at) VALUES (?,?,?,?,?,?)",
                  (tid, ttype, json.dumps(b), "working", "starting", time.time()))
    threading.Thread(target=run_task, args=(tid,), daemon=True).start()
    return {"task_id": tid, "status": "working", "say": "I'm on it. This usually takes a minute or two."}


@app.post("/tools/check_task")
async def check_task(req: Request):
    b = await body_of(req)
    t = get_task(b.get("task_id", ""))
    if not t:
        return {"status": "failed", "say": "I couldn't find that task."}
    out = {"status": t["status"], "step": t["step"]}
    if t["status"] == "working":
        out["say"] = f"Update: the agent is {t['step']}." if t["step"] and t["step"] not in ("starting",) else "The agent is opening the council website."
    if t["status"] == "needs_input":
        out["question"] = t["question"]
    if t["status"] == "done":
        out.update(result=t["result"], reference=t["reference"])
    if t["status"] == "failed":
        err = t["error"] or ""
        why = ("Your council doesn't have an online bin-day lookup. " if "no online bin-day lookup" in err
               else "The council's website couldn't find that address. " if "NOT_FOUND" in err else "")
        out["say"] = why + ("I couldn't finish this one, so " if not why else "") + \
            "I've passed it to a volunteer who will call you back."
    if t["status"] == "cancelled":
        out["say"] = "That task is cancelled. Nothing was sent to the council."
    return out


@app.post("/tools/cancel_task")
async def cancel_task(req: Request):
    b = await body_of(req)
    t = get_task(b.get("task_id", ""))
    if not t:
        return {"status": "failed", "say": "I couldn't find that task."}
    if t["status"] in ("done", "failed", "cancelled"):
        return {"status": t["status"], "say": "That task has already finished." + (f" Its reference is {t['reference']}." if t["reference"] else "")}
    if t["reference"]:  # the form went in before the caller said stop: be honest about it
        return {"status": t["status"], "say": f"I'm sorry, the form was already submitted, so it can't be cancelled from here. "
                                              f"The reference is {t['reference']}. A volunteer can ask the council to withdraw it."}
    with db.conn() as c:
        c.execute("UPDATE tasks SET status='cancelled', step='cancelled by caller', finished_at=? WHERE id=?", (time.time(), t["id"]))
    event(t["id"], "fail", "Cancelled by the caller. Nothing was submitted")
    for sid in (t["h_doer_session"], t["h_checker_session"]):
        if sid:
            H.close(sid)
    return {"status": "cancelled", "say": "Done, I've stopped. Nothing was sent to the council."}


@app.post("/tools/answer_task")
async def answer_task(req: Request):
    b = await body_of(req)
    upd(b.get("task_id", ""), answer=str(b.get("answer", "")).strip())
    event(b.get("task_id", ""), "answer", f"You answered: {str(b.get('answer', '')).strip()}")
    return {"status": "working", "say": "Thank you, I'll carry on."}


# ---------------------------------------------------------------- dashboard, queue, call page
def link(url, text):
    return f"<a href='{html.escape(url)}' target='_blank'>{text}</a>" if url else ""


def rows(sql, *a):
    with db.conn() as c:
        return c.execute(sql, a).fetchall()


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    ts = rows("SELECT * FROM tasks ORDER BY started_at DESC LIMIT 25")
    lines = []
    for ty, label in (("bin_day", "Bin collection day"), ("missed_bin", "Missed bin report")):
        q = "SELECT nav_seconds FROM tasks WHERE type=? AND used_route=? AND nav_seconds IS NOT NULL ORDER BY started_at DESC LIMIT 1"
        cold, warm = rows(q, ty, 0), rows(q, ty, 1)
        if cold and warm:
            lines.append(f"{label}: finding the form took <b>{cold[0][0]:.0f} s</b> on the first visit &rarr; <b>{warm[0][0]:.0f} s</b> with the remembered route")
    cmp_ = ("<div class='box'><b>Site memory</b><br>" + "<br>".join(lines) + "</div>" if lines else
            "<div class='box'><b>Site memory:</b> clear memory, then run the same task twice to compare navigation time.</div>")
    tr = "".join(
        f"<tr><td>{time.strftime('%H:%M:%S', time.localtime(t['started_at'] or 0))}</td><td>{t['type']}</td>"
        f"<td class='{'ok' if t['status'] == 'done' else 'bad' if t['status'] == 'failed' else ''}'>{t['status']}</td><td>{html.escape(t['step'] or '')}</td>"
        f"<td>{html.escape(t['question'] or '')}<br><i>{html.escape(t['answer'] or '')}</i></td><td>{html.escape(t['result'] or t['error'] or '')}</td>"
        f"<td>{'yes' if t['used_route'] else 'no'}</td><td>{t['agent_seconds'] or 0:.0f}</td><td>{t['nav_seconds'] if t['nav_seconds'] is not None else ''}</td>"
        f"<td>{link(t['view_url'], 'watch')}</td></tr>" for t in ts)
    return page("Dashboard", f"<h1>Dashboard</h1>{cmp_}<table><tr><th>Time</th><th>Task</th><th>Status</th><th>Step</th><th>Asked caller / answer</th>"
                             f"<th>Result</th><th>Used memory</th><th>Agent s</th><th>Find form s</th><th>Live view</th></tr>{tr}</table>"
                             "<p><a href='/admin/clear-memory'>Clear site memory</a> (before the demo)</p>", refresh=3)


@app.get("/volunteers", response_class=HTMLResponse)
def volunteers():
    ts = rows("SELECT * FROM tasks WHERE status='failed' ORDER BY started_at DESC")
    tr = "".join(f"<tr><td>{time.strftime('%H:%M', time.localtime(t['started_at'] or 0))}</td><td>{t['type']}</td>"
                 f"<td>{html.escape(t['details_json'] or '')}</td><td>{html.escape(t['error'] or '')}</td>"
                 f"<td>{link(t['view_url'], 'agent attempt')}</td></tr>" for t in ts)
    return page("Volunteer queue", "<h1>Volunteer queue</h1><p>Tasks the agent could not finish. A volunteer calls the person back.</p>"
                                   f"<table><tr><th>Time</th><th>Task</th><th>Caller details</th><th>Why</th><th>Link</th></tr>{tr}</table>", refresh=5)


@app.get("/admin/clear-memory")
def clear_memory():
    memory.clear()
    return RedirectResponse("/dashboard", status_code=303)


@app.get("/api/live")
def api_live(task: str = ""):
    with db.conn() as c:
        active = [dict(r) for r in c.execute(
            "SELECT id, type, status, started_at FROM tasks WHERE status IN ('working','needs_input') "
            "OR started_at > ? ORDER BY started_at DESC LIMIT 6", (time.time() - 600,))]
        t = (c.execute("SELECT * FROM tasks WHERE id=?", (task,)).fetchone() if task else None) or \
            c.execute("SELECT * FROM tasks ORDER BY started_at DESC LIMIT 1").fetchone()
        if not t:
            return {"task": None}
        ev = [dict(e) for e in c.execute("SELECT at, kind, text FROM events WHERE task_id=? ORDER BY at, rowid", (t["id"],))]
        cold = c.execute("SELECT agent_seconds, nav_seconds FROM tasks WHERE type=? AND used_route=0 AND status='done' "
                         "ORDER BY started_at DESC LIMIT 1", (t["type"],)).fetchone()
    d = dict(t)
    d["details"] = json.loads(d.pop("details_json") or "{}")
    end = d["finished_at"] or time.time()
    d["elapsed"] = round(end - (d["started_at"] or end))
    for e in ev:
        e["t"] = round(e["at"] - (d["started_at"] or e["at"]))
    return {"task": d, "events": ev, "first_visit": dict(cold) if cold else None, "active": active}


@app.get("/call", response_class=HTMLResponse)
def call():
    tpl = Path(__file__).with_name("call.html").read_text(encoding="utf-8")
    return HTMLResponse(tpl.replace("{{AGENT_ID}}", html.escape(os.environ.get("ELEVENLABS_AGENT_ID", ""))))


@app.get("/")
def root():
    return RedirectResponse("/call")
