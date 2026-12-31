# AGENTS.md

Guidance for AI coding agents (and humans) working on this repository.

## What this project is

A **refund approval agent** for an online store. A LangGraph graph drafts refund
decisions with an LLM; small refunds are paid automatically, refunds above a
threshold **pause for a human reviewer** (human-in-the-loop). Every action is
written to an audit log so Finance can see who decided what, and when.

The author is new to this stack and will present and record a demo of it.
Keep code **simple, readable and commented for a beginner**. Prefer clear over clever.

## Tech stack

| Layer | Choice |
|---|---|
| Agent graph | LangGraph (`interrupt()` + `Command(resume=...)`) |
| Checkpointer | `SqliteSaver` → `checkpoints.db` (must live on a persistent volume in Docker) |
| LLM | Google Gemini (`gemini-helium`, Interactions API, `store=False`) or Claude (`claude-opus-5-5`); both return the same JSON schema. `config.AI_PROVIDER` picks one |
| Offline fallback | Keyword rules in `nodes.ask_rules` (used when no API key, or `AI_MODE=rules`) |
| API | FastAPI + Uvicorn |
| Mock data | SQLite `refunds.db`: `orders`, `refund_requests`, `payments`, `audit_log` |
| Frontend | React (Vite, plain JavaScript) in `frontend/`, built to static files served by FastAPI |
| Tests | pytest (backend) |
| Deploy | Docker + `docker compose up` |

## Project layout

```
config.py        settings from env / .env (threshold, model, AI mode, DB paths, reviewers, secret key)
auth.py          reviewer accounts from REVIEWERS, PBKDF2 password hashes, HMAC-signed sign-in tokens
database.py      SQLite tables + helper functions (mock orders, payments, audit log)
nodes.py         the 5 graph steps: intake, assess, gate, execute, notify
graph.py         builds the graph; start_refund() and submit_decision() helpers
main.py          FastAPI app and endpoints (public + reviewer-only via Depends); serves the built React app
reset_demo.py    empties demo tables (never deletes the DB files: the server holds them open); --samples adds example refunds
money.py         format_inr(): rupee formatting with Indian digit grouping (₹12,34,567)
frontend/        React UI (Vite). Not signed in: PublicSite (SignInPage is the first page; SignUpPage #/signup;
                 CustomerPage #/request; AuthLayout.jsx = the look both account pages share).
                 Signed in: src/App.jsx loads data + picks the page; src/pages.js = sidebar pages in groups
                 (hash routing: #/queue, #/new, #/refunds, #/audit, #/orders, #/how); src/components/ = one file
                 per page/part; src/api.js = every server call + money()/when() formatters (en-IN);
                 src/examples.js = the one-click example requests (1 small, 3 large) used in the demo.
                 `npm run build` → frontend/dist, served by FastAPI at / (index.html sent with no-cache)
tests/           pytest: conftest.py points DBs at a temp dir + AI_MODE=rules BEFORE importing app code;
                 test_nodes.py, test_graph.py, test_api.py, test_money.py
```

## Graph

```
START → intake → assess → gate ─(final amount > 0)→ execute → notify → END
                            │  └─(final amount = 0)──────────→ notify
                            └─ amount at stake > threshold → interrupt() → wait for human
```

## Rules for changes

- **Threshold** comes only from `config.REFUND_THRESHOLD` (env `REFUND_THRESHOLD`, default 100). Never hard-code it.
- **Gate rule:** review is required when `max(requested_amount, drafted amount) > threshold`,
  so the AI cannot skip review by denying a large refund.
- **No side effects before `interrupt()`** in `gate`: LangGraph re-runs the node from the top on resume.
  Pending-review bookkeeping happens in `graph._save_outcome`.
- **Never trust the model blindly:** clamp amounts to `[0, refundable_amount]`; deny ⇒ amount 0.
- **Audit everything:** any new decision path must call `database.add_audit(run_id, actor, action, amount, details)`.
- **Endpoints** required by the brief: `POST /refunds`, `GET /refunds/pending`,
  `POST /refunds/{id}/decision` (approve / edit / reject), plus `GET /health`.
- **No secrets in the repo.** Keys go in `.env` (git-ignored); document new settings in `.env.example`.
- Escape any user text rendered in the UI (React does this by default; never use `dangerouslySetInnerHTML`).
- **Currency is Indian rupees (INR) everywhere.** Format with `format_inr()` (Python) or `money()` (React);
  never write `$`. Sample order prices are realistic INR; with the default ₹100 threshold, orders 1001/1003/1005
  go out automatically and the others need review.
- Frontend: plain JavaScript (no TypeScript), plain CSS in `src/styles.css`, no UI libraries; keep it beginner-readable.
- Design: clean and professional (Inter font). Solid white cards with a 1px border and a faint shadow on a calm grey
  page (no glass, no gradients); matte black sidebar (`--matte`); one blue (`--blue`) for links, buttons and the active
  page. Queue page: three total cards with coloured icons, then review cards in sections (header with "Needs review" +
  order pills, "Customer's reason" box, two equal amount boxes with the agent's box edged in its decision colour,
  actions in a grey footer). Status pills have a coloured dot: amber = waiting, green = paid, red = rejected (class names
  `marigold` / `leaf` / `refuse`). On laptops the sidebar can collapse to a 72px icon strip (saved in localStorage
  `sidebarCollapsed`); under 900px it is a slide-in drawer from a slim top bar.
  Sign-in page (#/login, no top bar): fills the whole screen, form on the left (logo, icons in inputs, show-password),
  solid blue panel on the right with a headline and a tilted tablet (`AppPreview.jsx`, static example data); phones show the form only.
  Customer page (#/request): solid blue header band, form card overlapping it with example product cards, and a side
  column (what happens next, check a refund).
  Don't add buttons for features that don't exist (no "Forgot password" / "Remember me").
  Sentence-case labels, no all-caps, no "→" in buttons; buttons say exactly what happens ("Approve ₹54,990", "Reject refund").
- A new API path must also be added to the dev proxy list in `frontend/vite.config.js`.
- **Sign-in:** reviewer endpoints use `Depends(signed_in_reviewer)` (401 without a valid token). Public: `POST /refunds`, `POST /signup`,
  `GET /refunds/{id}/status`, `POST /login`, `GET /health`, `GET /config`. Customers only ever get `customer_view()`.
  The audit actor for a decision is the signed-in account's name; never accept a reviewer name from the request body.
- **Four-eyes rule:** a reviewer cannot decide a refund they entered (`requested_by`); `submit_decision` raises
  `PermissionError` → 403. Accounts come from `.env` (`REVIEWERS`) or from
  sign-up (`reviewer_accounts` table, hashes only; `ALLOW_SIGNUP=false` turns it off). A new account may not reuse another
  reviewer's name or an app name like "system" or "agent". `reset_demo.py` keeps accounts. Never commit or print passwords.
- Keep the offline rules mode working: the demo must run with no API key.
- Docker: one image (Node stage builds React, Python stage runs it), non-root user, both DBs in `/data`
  (named volume `refund-data`), port from `$PORT`, `HEALTHCHECK` hits `/health`. `.env` is read at runtime via
  `env_file` and is excluded by `.dockerignore`, so keys never get baked into the image.
  New Python files must be added to the `COPY` line in the `Dockerfile`.
- Railway: `railway.json` + a volume mounted at `/data` + `RAILWAY_RUN_UID=0` (its volumes are owned by root).
  Never add a `VOLUME` line to the `Dockerfile`; Railway rejects it.
- HTTPS on a public server: the `caddy` service (`Caddyfile`) starts only with `COMPOSE_PROFILES=https` and serves
  `SITE_DOMAIN`. The app's own port is bound to 127.0.0.1, so the public can only reach it through Caddy.
- Every behavior change needs a test; run `.venv/bin/pytest` before finishing. Tests must never call the real AI.

## Commands

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # setup
.venv/bin/uvicorn main:app --reload --port 8000                       # run API + built UI on :8000
(cd frontend && npm install && npm run build)                         # build the React UI (restart API after first build)
(cd frontend && npm run dev)                                          # UI with live reload on :5173 (API must run on :8000)
.venv/bin/python reset_demo.py --samples                              # reset demo data (safe while server runs)
.venv/bin/pip install -r requirements-dev.txt && .venv/bin/pytest      # tests (temp DBs, offline rules, no API calls)
docker compose up --build                                             # run in Docker on :8000 (APP_PORT=8080 to change)
docker compose down                                                   # stop (data kept); `down -v` DELETES the data volume
```

## Roadmap

- [x] 1. Setup: venv, config, `.env.example`
- [x] 2. Mock database: orders, refund_requests, payments, audit_log
- [x] 3. Graph nodes: intake, assess, gate, execute, notify
- [x] 4. Graph + SQLite checkpointer; pause/resume survives restart
- [x] 5. API: `POST /refunds`, `GET /refunds/pending`, `POST /refunds/{id}/decision`, `GET /health`
       (errors: 404 unknown id, 409 already decided, 422 bad input)
- [x] 6. React frontend: stats, flow diagram, orders, new-request form, pending list with
       Approve / Edit / Reject, all runs, audit log (no polling: loads once, reloads after each action, plus a Refresh button)
- [x] 7. Tests (pytest, 97): nodes, graph pause/resume/restart, API endpoints and error codes
- [x] 8. `Dockerfile` + `docker-compose.yml` with a persistent volume for both SQLite files
       (verified: pending refund survives `restart` and `down`/`up`)
- [x] 9. README: architecture diagram, run, deploy, tests, threshold setting, audit log sample; push to GitHub
- [x] 9b. Reviewer sign-in, customer page, four-eyes rule
- [ ] 10. Deploy to a public URL; `/health` live
- [ ] 11. Demo script for a 5–8 minute recording (on the public URL, no API keys on screen)

## Submission checklist (from the brief)

- Repo (GitHub/GitLab) with source, tests, `Dockerfile`, `.env.example`, README; **no secrets**
- README: architecture diagram, how to run & deploy, how to run tests, how to set the threshold, sample audit log
- Public URL that stays live; starts with `docker compose up`; has `/health`
- Checkpointer writes to a DB on a **persistent volume** so a pending refund survives a restart
- Screen recording 5–8 min, ≥1080p, own voice-over, recorded on the public URL, no keys shown
