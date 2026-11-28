---
name: cognee-site-memory
description: Do-It Line site-route memory - store the navigation path that worked for each website and task in Cognee, retrieve it as a route hint for the next H run, with a SQLite fallback. Use when writing memory.py or measuring first vs second run speed.
---

# Site memory (Cognee, with a SQLite fallback)

**Idea (from the IBM STAIR paper, arXiv 2609.03874):** retrieval through a table of contents beats blind search. We keep a small table of contents for each website: which menu path reaches each task, the field labels, and what the confirmation looks like. The second visit skips exploring.

## Interface (keep it this small)
```python
def save_route(site: str, task: str, path: str, notes: str = "") -> None: ...
def get_route(site: str, task: str) -> str | None: ...   # returns e.g. "Home > Bins and recycling > Report a missed collection"
```
Route hint added to the Doer prompt: `"Known route: {path}. Go there directly. {notes}"`

## Cognee (check the installed version's API; it changes between versions)
```python
import cognee, asyncio
async def _save(site, task, path, notes):
    await cognee.add(f"SITE: {site} | TASK: {task} | ROUTE: {path} | NOTES: {notes}", dataset_name="site_routes")
    await cognee.cognify(datasets=["site_routes"])
async def _get(site, task):
    res = await cognee.search(query_text=f"ROUTE for TASK {task} on SITE {site}")
    # pull the 'ROUTE: ...' text out of the results; return None if not found
```
- `cognify` needs an LLM key (`LLM_API_KEY`; set the provider in the env vars per the Cognee docs). It can be slow, so run `_save` in a background thread after the task is done, not while the caller waits.
- Newer versions may expose `cognee.remember` and `cognee.recall`. Use whichever the installed version documents.

## SQLite fallback (switch at 14:45 if Cognee isn't working)
Table `routes(site, task, path, notes, updated_at)`, primary key `(site, task)`. Same two functions. In the pitch, say plainly that routes are stored in SQLite and Cognee is the next step.

## Getting a measurable demo
- Run 1 has no route, so the Doer explores Elmfield's home page with several menus.
- Run 2 has the route hint, so it goes straight to the form.
- Store `run_seconds` for each task and show "Run 1: X s, Run 2: Y s" on the dashboard. **Measure real numbers; never hard-code them.**
- Before the demo, clear the memory so run 1 is genuinely a first run.
