# Do-It Line

Hackathon prototype for the Computer Use Agents Hackathon, London, 28 Nov 2026. **Submit by 15:45.**
A caller speaks to an ElevenLabs voice agent. An H computer-use agent does a council task on a website, a second H run verifies it, Cognee remembers the site route, and Zendesk gets the failures.

- Spec: `docs/PRD.md` (PDF: `docs/Do-It-Line-PRD.pdf`). Research: `docs/research.md`.
- Build order and time boxes: use the `doit-build-plan` skill. Do not build stretch goals before the 14:00 milestone.
- Sponsor integrations: the `h-agents`, `elevenlabs-voice-tools` and `cognee-site-memory` skills.

## Conventions
- One FastAPI app (`app.py`) serves everything: `/elmfield/*` (fictional council), `/tools/*` (ElevenLabs webhooks), `/call` (widget page), `/dashboard`.
- SQLite file `doit.db`. Tables: `tasks`, `reports` (schema in PRD section 5).
- Secrets only in `.env`, which must be gitignored. Never commit keys.
- H prompts end with a strict reply format: `REFERENCE:`, `NEEDS_INPUT:`, `NEXT:`, `PATH:`, `VERIFIED:`, `NOT_FOUND`. Parse with regex and treat anything else as failure.
- Elmfield is fictional. Never use a real council's name, logo or branding on our pages.
- Keep it simple: plain HTML forms with clear `<label>`s, no JS frameworks, and no CAPTCHA.
- The prototype handles no logins, payments or health data, and always confirms before submitting.
