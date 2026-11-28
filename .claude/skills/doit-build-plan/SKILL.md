---
name: doit-build-plan
description: Do-It Line hackathon build plan - time-boxed blocks 12:00 to 15:45, go/no-go checks, fallbacks, Elmfield site spec, dashboard, demo and submission checklist. Use at the start of any build step to check what to do next and what to skip.
---

# Do-It Line build plan (submit by 15:45)

Full spec: `docs/PRD.md`. **Rule: get one thing working end to end by 14:00, then add features. If a block overruns by 15 minutes, take its fallback.**

## Blocks
| Time | Block | Done when | Fallback |
|---|---|---|---|
| 12:00 to 12:30 | Setup: `.env`, deps, uvicorn and cloudflared tunnel; **go/no-go** H run on a real council bin lookup | H returns `NEXT:` lines from a real council site | Try a second council; else run Task A on Elmfield too |
| 12:30 to 13:15 | Elmfield pages and `h_runner.py` (Doer) | CLI run: `NEEDS_INPUT` → answer → `REFERENCE: ELM-…` | Resume by starting a new run that includes the answer |
| 13:15 to 14:00 | `/tools/*` endpoints, ElevenLabs agent, `/call` page | **MILESTONE:** full missed-bin run by voice | Stop adding features; fix this first |
| 14:00 to 14:30 | Checker run and Zendesk handoff | Only `VERIFIED` → `done`; a failure creates a ticket | Skip Zendesk, log the failure on the dashboard |
| 14:30 to 15:00 | Site memory (`cognee-site-memory` skill) | Run 2 is faster than run 1, measured | **14:45:** SQLite routes |
| 15:00 to 15:20 | `/dashboard`, 2 rehearsals, **record the backup video** | Video saved | — |
| 15:20 to 15:45 | README, push, submission form | Submitted | — |

## Elmfield Council (fictional; clearly labelled "Demo council")
- `/elmfield`: home page with 5 to 6 menu links (Council tax, Parking, Bins and recycling, Planning, Libraries). Only Bins goes anywhere, so run 1 has to explore.
- `/elmfield/bins` → link "Report a missed collection"
- `/elmfield/bins/missed`: **step 1** fields: Postcode, House number, Bin type (select: General waste, Recycling, Garden waste) → Continue. **Step 2** asks "Was your bin out by 7am on collection day?" (Yes/No radio) → Submit. Confirmation: "Your reference is ELM-12345".
- `/elmfield/track`: Reference field → "Status: Received, collection within 2 working days", or "Reference not found".
- Plain HTML, real `<label for>` on every field, large text. No JS needed.

## Dashboard `/dashboard`
Table: time, task, caller, status, question asked or answered, reference, verified, seconds, H live-view link. A box at the top: "Run 1 vs Run 2: X s vs Y s". Refresh with `<meta http-equiv="refresh" content="3">`.

## Never do today
Real phone numbers, logins, payments, GP or health forms, real council branding, hard-coded timings, debugging on stage.

## Submission checklist
- [ ] Public repo, README (problem, video link, architecture, how to run, sponsors), `.env` gitignored
- [ ] Demo video under 3 minutes
- [ ] Screenshots: H live view, dashboard, Elmfield confirmation
- [ ] Submission text: PRD section 9
- [ ] Sponsors listed: H Agents API, ElevenLabs, Cognee (or the fallback, stated honestly), Zendesk
