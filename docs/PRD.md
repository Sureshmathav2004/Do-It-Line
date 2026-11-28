# Do-It Line: Product Requirements and 4-Hour Build Plan

*Computer Use Agents Hackathon, London, 28 Nov 2026. Submit by 15:45 (deadline 16:00 per the event notes; confirm with organisers).*

## 1. Problem

About 8 million UK adults lack basic digital skills, 2.2 million are offline, and over 2 million live with sight loss. Councils, GP practices and utilities are now online-first, and since October 2025 GP practices must keep online request forms open all day. People who can't use these websites are left behind, or depend on family to do every task for them. See docs/research.md for sources.

## 2. Solution

A voice line. The caller says what they need. An H computer-use agent does the task on the real website, asks the caller by voice if the form needs something unexpected, has a second agent verify the result, and reads back the outcome. Cognee remembers each site's route, so repeat tasks get faster. Failures go to a human volunteer through Zendesk.

## 3. Users

| User | Need |
|---|---|
| Caller (older, sight loss, limited English, offline) | Get a council task done by talking, and hear a reference number |
| Volunteer or carer (Zendesk) | Pick up tasks the agent couldn't finish |
| Judges | Watch a live agent use a real website, check itself and learn |

## 4. Scope

| In the prototype | Where it runs | Purpose |
|---|---|---|
| Task A: "When is my bin collection?" | Real London council bin-lookup page (read-only) | Proves it works on a real site |
| Task B: "Report my missed bin" | Elmfield Council, a fictional site we build | Safe form submission |
| Asks the caller mid-task | Elmfield form step 2: "Was your bin out by 7am?" | Unique workflow 1 |
| Checker agent | Second H run on /elmfield/track | Unique workflow 2 |
| Site memory | Cognee route hint on later runs | Unique workflow 3 |
| Human handoff | Zendesk ticket on failure or unsupported task | Safety net |
| Dashboard | Tasks, status, live-view link, times for runs 1 and 2 | Demo visibility |

**Out of scope:** real phone numbers (use the web widget), GP and health forms, logins, payments, parallel fan-out (stretch goal), and AWS deployment (stretch goal).

**Safety rules:** confirm before submitting; never ask for passwords or card details; direct emergencies to 999 or 111; Elmfield is clearly fictional.

## 5. Architecture

One FastAPI app behind one cloudflared tunnel URL, used by both the H cloud browser and the ElevenLabs webhooks.

1. The caller talks to the ElevenLabs agent (web widget). It collects the task, postcode and house number, and confirms them.
2. The agent calls start_task. The backend looks up the route in Cognee, starts the H Doer, and returns task_id at once.
3. The agent calls check_task about every 10 seconds and says "still working".
4. On needs_input, the agent asks the caller, then calls answer_task. The backend resumes the Doer, or starts a new run that includes the answer.
5. On REFERENCE, the backend starts the H Checker on /elmfield/track. Only VERIFIED sets the status to done.
6. On done, the agent reads the reference back and Cognee saves the route. On failure, a Zendesk ticket opens and the agent promises a volunteer callback.

### Voice tools (ElevenLabs webhook tools)

| Tool | Input | Returns |
|---|---|---|
| start_task | task_type (bin_day or missed_bin), postcode, house_number, bin_type?, caller_name | task_id, status=working |
| check_task | task_id | status (working, needs_input, done, failed), question?, result?, reference? |
| answer_task | task_id, answer | status=working |

### H prompts (agent h/web-surfer-flash)

- **Doer B:** Go to {BASE_URL}/elmfield. Find how to report a missed bin collection. Fill Postcode, House number and Bin type. If the form asks a question you can't answer, STOP and reply only NEEDS_INPUT: question. Otherwise submit and reply REFERENCE: number, then PATH: the menu path you used. {route_hint}
- **Checker:** Go to {BASE_URL}/elmfield/track. Enter reference {ref}. Reply only VERIFIED: status, or NOT_FOUND.
- **Doer A:** Go to {COUNCIL_URL}. Find the bin collection days for {postcode}, house {house_number}. Reply only NEXT: bin type on date, one line per bin.
- **Route hint:** Known route: Home > Bins and recycling > Report a missed collection. Go there directly.

### Data (SQLite)

- tasks: id, type, details_json, status, question, answer, reference, result, path, h_doer_session, h_checker_session, started_at, finished_at, run_seconds
- reports: reference, postcode, house_number, bin_type, out_by_7am, created_at

### Elmfield pages

- /elmfield: home page with several menus, including Bins and recycling
- /elmfield/bins/missed: step 1 asks postcode, house number and bin type; step 2 asks "Was your bin out by 7am?"; submitting shows reference ELM-xxxxx
- /elmfield/track: reference lookup

### Technology

| Tech | Job |
|---|---|
| ElevenLabs Agents | Voice conversation and the 3 webhook tools |
| H Agents API | Doer and Checker browser runs, plus the live view |
| Cognee | Site-route memory (SQLite fallback if it isn't working by 14:45) |
| Zendesk | Human handoff tickets |
| FastAPI, SQLite, Jinja | Backend, Elmfield site and dashboard |
| cloudflared | Public URL (AWS deployment is a stretch goal) |

A general LLM is used only inside Cognee, which needs one to extract entities. No sponsor tool provides a general text LLM endpoint for it.

## 6. Build plan (12:00 to 15:45)

**Rule:** get one thing working end to end by 14:00. If a block overruns by 15 minutes, use its fallback.

**Block 1, 12:00 to 12:30: setup and go/no-go**
- [ ] Repo, .env (HAI_API_KEY, ELEVENLABS_API_KEY, ZENDESK_*, LLM_API_KEY, PUBLIC_URL, COUNCIL_URL)
- [ ] pip install fastapi uvicorn jinja2 hai-agents httpx cognee
- [ ] Start uvicorn on port 8000, run cloudflared tunnel, and set PUBLIC_URL
- [ ] GO/NO-GO: an H run on a real council bin lookup. If blocked, try a second council, then Elmfield.

**Block 2, 12:30 to 13:15: Elmfield and the Doer**
- [ ] Elmfield pages and the reports table
- [ ] h_runner.py: start, poll, and parse REFERENCE, NEEDS_INPUT, NEXT and PATH replies
- [ ] Command-line test: the run reaches NEEDS_INPUT, then resumes to REFERENCE

**Block 3, 13:15 to 14:00: voice**
- [ ] /tools/start_task, /tools/check_task and /tools/answer_task, with H running in a background thread
- [ ] ElevenLabs agent prompt, 3 webhook tools, and the /call page with the widget
- [ ] MILESTONE 14:00: a full missed-bin run by voice

**Block 4, 14:00 to 14:30: Checker and handoff**
- [ ] Checker run; only VERIFIED sets the status to done
- [ ] Zendesk ticket on failure or an unsupported task

**Block 5, 14:30 to 15:00: site memory**
- [ ] Save the route to Cognee on done; add the route hint on start
- [ ] Record run_seconds for run 1 and run 2
- [ ] DECIDE 14:45: Cognee, or the SQLite fallback

**Block 6, 15:00 to 15:20: dashboard and recording**
- [ ] /dashboard
- [ ] Two rehearsals, then record the backup video

**Block 7, 15:20 to 15:45: submit**
- [ ] README, push to GitHub, submission form, and submit by 15:45

**Stretch goals:** AWS deployment, a non-English demo line, the "moving house" parallel fan-out.

## 7. Demo script (3 minutes)

1. (20 s) The problem and the one-line pitch.
2. (40 s) Task A live on a real council site, with the H live view showing.
3. (60 s) Task B on Elmfield: the mid-task question, then the Checker verifies the reference.
4. (30 s) Run Task B again; the dashboard shows run 1 against run 2.
5. (30 s) Close: "Chatbots tell you what to do; Do-It Line does it, checks it, and learns."

If the live run stalls, switch to the recorded video immediately.

## 8. Success criteria

- [ ] A full voice run of Task B ends with a reference that has been verified
- [ ] The mid-task question is asked and answered by voice
- [ ] Run 2 is measurably faster than run 1, and the dashboard shows it
- [ ] Task A works on a real council site, or the fallback is stated honestly
- [ ] A failed task creates a Zendesk ticket
- [ ] The backup video is recorded before 15:20

## 9. Submission text (draft)

**Do-It Line: get online tasks done with one phone call.** Millions of people in the UK can't easily use the websites that public services now depend on. Do-It Line is a voice agent you call and talk to. An H computer-use agent then does the task on the real website: it looks up your bin day or reports a missed collection. If the form asks something unexpected, the agent pauses and asks you by voice. A second H agent independently checks the result before you're told it's done. Cognee remembers each website's route, so repeat tasks are much faster. Tasks it can't finish go to a human volunteer through Zendesk. Built with H Agents API, ElevenLabs Agents, Cognee and Zendesk.
