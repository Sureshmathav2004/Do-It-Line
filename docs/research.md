# Do-It Line: Research Brief

*Computer Use Agents Hackathon, London. Compiled 28 Nov 2026 from web searches. Re-check any figure before it goes on a slide.*

## 1. The idea in one line

Do-It Line is a phone line where anyone can say what they need done online. An AI computer-use agent does it on the real website, checks that it worked, and reads back the result.

## 2. The problem

Public services in England are now "digital first". People who can't use websites are being left behind.

| Evidence | Figure | Source |
|---|---|---|
| UK adults without basic digital skills | about 8 million | [Good Things Foundation, Digital Nation 2026](https://www.goodthingsfoundation.org/discover/our-news/our-news-2026/digital-nation-2026-data-launch) |
| UK adults offline | 2.2 million | same |
| Adults online but facing barriers | 34 million | same |
| Over-65s in England who are digitally excluded | 1.4 million (13%) | [Age UK](https://www.ageuk.org.uk/latest-press/articles/age-uk-unveils-ground-breaking-analysis-of-where-our-older-population-is-on-the-digital-inclusion-spectrum-and-calls-on-the-government-to-get-digital-done-right/) |
| People living with sight loss in the UK | more than 2 million | [RNIB](https://www.rnib.org.uk/professionals/knowledge-and-research-hub/key-information-and-statistics) |
| GP practices required to keep online consultation forms open in core hours | since 1 Oct 2025 | [gov.uk](https://www.gov.uk/government/news/online-gp-appointment-requests-available-everywhere-from-today) |
| Online GP requests | 6.5m in Sept 2025; 83m in the 12 months to March 2026 | [Digital Health](https://www.digitalhealth.net/2025/10/online-gp-consultation-submissions-rise-to-6-5m-a-month/), [NHS England](https://www.england.nhs.uk/2026/03/record-gp-access-figures/) |
| Patients directed to online forms | 1 in 3, with critics calling it "dehumanising" | [Eastern Eye](https://www.easterneye.biz/digital-gp-booking-older-patients-excluded-dehumanised-report/) |
| Council "offline" routes still failing | mystery shoppers "sent around in circles" | [Age UK London, Access Denied II](https://www.ageuk.org.uk/london/about-us/news/articles/2025/access-denied-ii/) |

**Research backing:** a 2025 paper proposes voice AI over a landline so people can use online services without digital skills ([SciTePress](https://scitepress.org/publishedPapers/2025/132593/pdf/index.html)). It is a proposal, not a deployed service.

## 3. Who it helps

- Older people (Margaret, 78, reports a missed bin with one call)
- Blind and partially sighted people
- People with limited English. ElevenLabs is multilingual.
- People with low literacy or learning disabilities
- People with no internet or smartphone; a landline is enough
- Carers and families who currently do these tasks on someone's behalf
- Councils and the NHS: fewer phone calls, and more use of the online systems they already paid for

## 4. Scenarios

| Area | The caller says | The agent does | In the prototype? |
|---|---|---|---|
| Council | "When's my bin collection?" | Postcode lookup on the council site | **Yes, on a real council site** |
| Council | "My bin wasn't collected." | Fills the missed-bin form and returns the reference | **Yes, on the fictional Elmfield site** |
| Council | Pothole, fly-tipping, streetlight | Report form | Pitch only |
| Health | Ask my GP / repeat prescription | Practice online form | Pitch only (sensitive) |
| Health | Nearest open pharmacy | NHS service finder | Pitch only |
| Transport | Delay Repay, Freedom Pass, Blue Badge | Claim or renewal forms | Pitch only |
| Housing | Damp or mould repair (Awaab's Law) | Landlord repair form | Pitch only |
| Life admin | "I've moved house" | Council, GP and electoral register in parallel | Stretch goal |
| Safety | "There's a gas smell" | **No website.** Tells the caller to ring 0800 111 999 now | Hard rule |

## 5. Competition (checked 28 Nov 2026)

| Who | What | Difference |
|---|---|---|
| [Nini](https://www.producthunt.com/products/nini/makers) | Phone or text assistant for seniors: appointments, rides, refills | US-focused; no source shows it filling website forms |
| [Aira Explorer](https://ixd.prattsi.org/2026/02/assistive-technology-aira-explorer-app/) | Trained **humans** help blind users with online tasks | Human-run, app-based, paid |
| [Be My Eyes](https://bemyeyes.com/fr/bme-ai) | AI describes screens and photos | Describes; doesn't act |
| CallieCare, Joy Calls, QuikTok, Meela | AI phone companions | Companionship, not tasks |
| [Assindo](https://dev.to/assindo/ai-phone-assistant-for-seniors-handle-the-calls-that-feel-impossible-3e8e) | AI makes phone calls for you | Phone, not websites |
| ChatGPT agent, Comet, Alexa+ | General web agents | Need a device and digital skills |
| Council phone lines, Age UK volunteers | Human help | Limited hours and capacity |

**Pitch line:** "Others describe the screen, keep you company, or use humans. Do-It Line does the task on the website for you, over an ordinary phone call."

## 6. What makes the workflow unique

1. **Phone-in-the-loop.** The browser agent pauses and asks the caller by voice ("Was your bin out by 7 am?"), then continues.
2. **Doer and Checker.** A second, independent H run verifies the result on the site before the caller hears "done".
3. **Site memory, inspired by the IBM paper.** Cognee stores a table-of-contents style route for each site, so later runs go straight to the right page. The IBM paper (STAIR, arXiv 2609.03874) found retrieval through a table of contents beat length-based chunking: Recall@1 82.6% against 59.5% for BM25, with hallucination below 0.05%. Do-It Line applies the same idea to website navigation.
4. **Parallel fan-out** (stretch goal): several sites in one request.

## 7. Sponsor technology notes

**H Company Agents API** (docs: https://hub.hcompany.ai/llms.txt)
- `pip install hai-agents` (Python 3.10 or later). Auth via the `HAI_API_KEY` environment variable (Bearer token).
- Base URL: EU `https://agp.eu.hcompany.ai/api/v2` (the default); US `https://agp.hcompany.ai/api/v2`.
- `Client().run_session(agent="h/web-surfer-flash", messages="...")` blocks until done. `client.start_session(...)` doesn't block.
- Results: `wait_for_completion()`, `stream()`, `GET /sessions/{id}/status`, `latest_answer`, or webhooks.
- Live view: `agent_view_url`. `POST /sessions/{id}/share` makes a public link.
- Limits: Free tier allows 3 sessions at once; 10 cloud starts per minute per user.
- **The cloud browser can't reach localhost.** Use a public tunnel URL.
- Can fill forms (`click_web`, `write`, `select_option`) in visual mode.

**ElevenLabs Agents**
- Webhook ("server") tools: ElevenLabs calls your HTTPS endpoint with parameters generated from the conversation. Attach them to the agent via `tool_ids`.
- Use the web widget for the demo. Phone numbers need Twilio, which is out of scope.
- Request payload, timeout and retry details weren't confirmed. Log the raw request first.

**Cognee:** `add` → `cognify` → `search` (async Python). It needs an LLM key for `cognify`. Check the current API: newer versions may use `remember` and `recall`.

**Zendesk:** `POST https://{subdomain}.zendesk.com/api/v2/tickets.json`, basic auth `{email}/token:{api_token}`.

## 8. Risks

| Risk | Mitigation |
|---|---|
| Real council site blocks bots or shows a CAPTCHA | Test at 12:30; keep a second council in reserve; fall back to Elmfield |
| H runs take minutes | Voice agent polls `check_task` with reassuring lines |
| Resuming a paused H session | Try a session message; fallback is a new run that includes the answer |
| Cognee setup | Decide at 14:45; SQLite route store as fallback |
| Sensitive data | Prototype handles no logins, payments or health data, and confirms before submitting |
| Impersonating a real council | Elmfield is fictional and clearly labelled |
