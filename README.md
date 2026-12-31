# Refund Approval Agent

An AI agent that drafts refund decisions for an online store in India.
**Small refunds are paid automatically. Anything above a set amount (default ₹100) pauses and waits for a person** to approve, edit or reject it.
Every step is written to an audit log, so Finance can see who decided what, and when.

Built with **LangGraph** (agent graph with human-in-the-loop), **Gemini** or **Claude** (decision drafting), **FastAPI** (API), **React** (reviewer UI) and **SQLite** (mock data, audit log and graph checkpoints), packaged with **Docker**.

---

## Contents

- [Architecture](#architecture)
- [Run it with Docker](#run-it-with-docker)
- [Reviewer sign-in](#reviewer-sign-in)
- [Set the approval threshold](#set-the-approval-threshold)
- [All settings](#all-settings)
- [API](#api)
- [Run the tests](#run-the-tests)
- [Deploy](#deploy)
- [Audit log sample](#audit-log-sample)
- [Local development (without Docker)](#local-development-without-docker)
- [Project structure](#project-structure)
- [Design decisions](#design-decisions)

---

## Architecture

```mermaid
flowchart LR
    reviewer(["Reviewer<br/>(browser)"])
    customer(["Customer / client<br/>(POST /refunds)"])

    subgraph container["Docker container"]
        ui["React reviewer UI<br/>(built static files)"]
        api["FastAPI<br/>main.py"]
        graph["LangGraph agent<br/>graph.py + nodes.py"]
    end

    subgraph volume["Persistent volume /data"]
        refunds[("refunds.db<br/>orders · payments<br/>refund_requests · audit_log")]
        checkpoints[("checkpoints.db<br/>paused graph runs")]
    end

    ai["Gemini API (gemini-helium)<br/>or Claude API"]

    reviewer --> ui --> api
    customer --> api
    api --> graph
    graph -- "assess: draft decision" --> ai
    graph --> refunds
    graph -- "SqliteSaver checkpointer" --> checkpoints
```

### The agent graph

```mermaid
flowchart TD
    start((START)) --> intake
    intake["intake<br/>look up the order,<br/>work out refundable amount"] --> assess
    assess["assess<br/>AI drafts approve / partial / deny,<br/>amount and reason"] --> gate
    gate{"gate<br/>amount at stake<br/>&gt; threshold?"}
    gate -- "no" --> route
    gate -- "yes: interrupt()<br/>wait for a human" --> human["Reviewer:<br/>approve / edit / reject"]
    human -- "Command(resume=...)" --> route
    route{"final amount<br/>&gt; 0?"}
    route -- "yes" --> execute["execute<br/>record payment"]
    route -- "no" --> notify
    execute --> notify["notify<br/>draft customer message"]
    notify --> finish((END))
```

| Step | File | What it does |
|---|---|---|
| `intake` | `nodes.py` | Reads the request (order id, reason, amount) and looks the order up in the mock `orders` table. Subtracts anything already refunded. |
| `assess` | `nodes.py` | The AI (Gemini, or Claude) drafts a decision (`approve`, `partial` or `deny`), an amount and a short reason, as structured JSON. Without an API key (or if the call fails) a rule-based fallback is used. The amount is always clamped to what can be refunded. |
| `gate` | `nodes.py` | If the amount at stake is above the threshold, calls LangGraph's `interrupt()`: the run is saved to `checkpoints.db` and pauses. Otherwise it continues automatically. |
| `execute` | `nodes.py` | Records the refund in the mock `payments` table. |
| `notify` | `nodes.py` | Drafts the message to the customer. |

When a reviewer decides, `POST /refunds/{id}/decision` resumes the paused run with `Command(resume={...})`. Because the checkpointer writes to a database on a persistent volume, **a pending refund survives a server restart**.

---

## Run it with Docker

You need [Docker](https://docs.docker.com/get-docker/) with Docker Compose.

```bash
git clone https://github.com/rubyroy21/refund-approval-agent.git
cd refund-approval-agent
cp .env.example .env        # then set reviewer passwords (and optionally GEMINI_API_KEY)
docker compose up --build
```

Open **http://localhost:8000**: reviewers sign in there; customers click *Ask for a refund* (`/#/request`). Health check: **http://localhost:8000/health** → `{"status":"ok"}`.

- No API key? It still works: decisions are drafted by the built-in offline rules (the sidebar shows *Offline rules*).
- Add demo data: `docker compose exec app python reset_demo.py --samples`
- Stop: `docker compose down` (data is kept). `docker compose down -v` **deletes** the data volume.
- Use another port: `APP_PORT=8080 docker compose up --build`

---

## Reviewer sign-in

The app has two sides:

- **Customers** (no sign-in): ask for a refund and check it later with the reference they are given. They see only the result, never the agent's notes.
- **Reviewers** (sign-in required): the review queue, all refunds, the audit log and the orders.

New reviewers click **Create an account** on the sign-in page. Set `ALLOW_SIGNUP=false` to turn that off.
Sign-up is open so this demo is easy to try; a real store should turn it off, because any reviewer can approve refunds.

Whoever runs the server can also set accounts in `.env` (never in the repo):

```bash
# .env   username:password:Display name, separated by commas
REVIEWERS=priya:a-long-random-password:Priya (Finance),sam:another-long-password:Sam (Finance)
SECRET_KEY=paste-the-output-of: python3 -c "import secrets; print(secrets.token_hex(32))"
```

- Passwords are kept only as salted PBKDF2 hashes (accounts created on the page are saved in `refunds.db`); sign-in returns a signed token that expires after `TOKEN_HOURS`.
- The audit log records the **signed-in reviewer's name**, so nobody can decide under someone else's name.
- **Four-eyes rule:** a reviewer who enters a refund for a customer cannot decide that refund; another reviewer must.

---

## Set the approval threshold

Refunds **above** the threshold need a human; refunds at or below it are paid automatically. The default is **₹100**.

Set `REFUND_THRESHOLD` in `.env`, then restart:

```bash
# .env
REFUND_THRESHOLD=500
```

```bash
docker compose up -d        # picks up the new value
```

On a hosting service, set `REFUND_THRESHOLD` as an environment variable in its dashboard.
The value is read in `config.py` and is never hard-coded anywhere else; the UI shows the current value.

> The gate compares the threshold with the **larger** of the amount the customer asked for and the amount the AI drafted, so the AI cannot skip review by denying a large refund.

---

## All settings

All settings come from environment variables (or `.env`). See [`.env.example`](.env.example).

| Variable | Default | Meaning |
|---|---|---|
| `REFUND_THRESHOLD` | `100` | Refunds above this many rupees need a human reviewer. |
| `GEMINI_API_KEY` | *(empty)* | Google Gemini key ([free tier](https://aistudio.google.com/apikey)). Never commit it. |
| `GEMINI_MODEL` | `gemini-helium` | Gemini model that drafts decisions. |
| `ANTHROPIC_API_KEY` | *(empty)* | Claude key, if you prefer Claude. With no key at all, the offline rules are used. |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Claude model that drafts decisions. |
| `AI_MODE` | `auto` | `auto` (Gemini if its key is set, else Claude, else rules), `gemini`, `claude`, or `rules`. |
| `DATABASE_PATH` | `refunds.db` (`/data/refunds.db` in Docker) | Orders, payments, requests and audit log. |
| `CHECKPOINT_PATH` | `checkpoints.db` (`/data/checkpoints.db` in Docker) | LangGraph checkpoints (paused runs). |
| `REVIEWERS` | *(empty)* | Reviewer accounts: `username:password:Display name`, comma-separated. Never commit it. |
| `ALLOW_SIGNUP` | `true` | Whether new reviewers can create their own account on the page. |
| `SECRET_KEY` | *(random at start-up)* | Signs sign-in tokens. Set it so sign-ins survive a restart. |
| `TOKEN_HOURS` | `8` | How long a sign-in lasts. |
| `PORT` | `8000` | Port inside the container (hosting services often set this). |
| `APP_PORT` | `8000` | Port on your computer for `docker compose`. |
| `COMPOSE_PROFILES` | *(empty)* | Set to `https` on a public server to start Caddy (HTTPS). |
| `SITE_DOMAIN` | `localhost` | The public domain name Caddy gets a certificate for. |

---

## API

Interactive docs: **http://localhost:8000/docs**

| Method | Path | Who | Description |
|---|---|---|---|
| `POST` | `/refunds` | anyone | Start a run. Body: `{"order_id": "1002", "reason": "...", "amount": 2999}`. Returns `completed`, `rejected` or `pending_review`. Customers get a short answer; a signed-in reviewer gets the full row. |
| `GET` | `/refunds/{id}/status` | anyone | A customer checks their refund by reference. |
| `POST` | `/signup` | anyone | Create a reviewer account. Body: `{"name": "...", "username": "...", "password": "..."}`. Returns a token. |
| `POST` | `/login` | anyone | Body: `{"username": "...", "password": "..."}`. Returns a token. |
| `GET` | `/health`, `/config` | anyone | Health check; threshold and AI mode (never the API key or passwords). |
| `GET` | `/refunds/pending` | reviewer | Runs waiting for a human decision. |
| `POST` | `/refunds/{id}/decision` | reviewer | Resume a paused run. Body: `{"action": "approve" \| "edit" \| "reject", "amount": 1200, "reason": "..."}`. `amount` is required for `edit`. The reviewer is the signed-in account. |
| `GET` | `/me`, `/refunds`, `/refunds/{id}`, `/audit`, `/orders`, `/stats` | reviewer | Who is signed in; all runs; one run; audit log; orders; numbers. |

"Reviewer" endpoints need the header `Authorization: Bearer <token>`.
Errors: `401` not signed in, `403` deciding a refund you entered yourself, `404` unknown refund id, `409` refund already decided or username taken, `422` invalid input.

```bash
# a customer starts a refund that needs review
curl -X POST localhost:8000/refunds -H 'content-type: application/json' \
     -d '{"order_id":"1002","reason":"I changed my mind","amount":2999}'

# a reviewer signs in (use your own username and password from .env)
TOKEN=$(curl -s -X POST localhost:8000/login -H 'content-type: application/json' \
     -d '{"username":"priya","password":"YOUR-PASSWORD"}' | python3 -c 'import sys,json; print(json.load(sys.stdin)["token"])')

# ...and approves it
curl -X POST localhost:8000/refunds/<run_id>/decision -H "Authorization: Bearer $TOKEN" \
     -H 'content-type: application/json' -d '{"action":"approve"}'
```

---

## Run the tests

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest -v
```

97 tests, about 3 seconds. They use a temporary database and the offline rules, so they never touch your data and never call the paid API.

| File | Covers |
|---|---|
| `tests/test_nodes.py` | Each graph step: order lookup, rule decisions, AI amount clamping, choosing the AI, fallback when it fails, customer messages. |
| `tests/test_graph.py` | Auto refunds, pausing at the gate, approve / edit / reject, threshold from config, no double refunds, **pending refund survives a restart**. |
| `tests/test_api.py` | Every endpoint and error code; sign-in (wrong password, expired / tampered tokens); reviewer pages need sign-in; the audit log uses the signed-in name; the four-eyes rule. |
| `tests/test_money.py` | Rupee formatting with Indian digit grouping (₹1,00,000). |

---

## Deploy

The app is one Docker image. Any host that can run `docker compose up` with a persistent disk works.

**On Railway (HTTPS included):**

1. In [Railway](https://railway.com), create a project from this GitHub repo. It builds the `Dockerfile` and reads [`railway.json`](railway.json).
2. Attach a **volume** to the service with mount path **`/data`**. Without it, every restart loses the data.
3. Set these variables on the service:

   | Variable | Value |
   |---|---|
   | `GEMINI_API_KEY` | your Gemini API key |
   | `REVIEWERS` | `username:password:Display name`, comma-separated |
   | `SECRET_KEY` | output of `python3 -c "import secrets; print(secrets.token_hex(32))"` |
   | `REFUND_THRESHOLD` | `100` |
   | `PORT` | `8000` |
   | `RAILWAY_RUN_UID` | `0` (Railway mounts volumes as root, so the app needs this to write to `/data`) |

4. Under *Settings → Networking*, generate a domain (port `8000`), then open `https://<domain>/health`.

To see a pending refund survive a restart, use *Restart* on the current deployment.

**On a Linux server (Ubuntu, with ports 80 and 443 open):**

```bash
# on the server
curl -fsSL https://get.docker.com | sh      # install Docker
git clone https://github.com/rubyroy21/refund-approval-agent.git
cd refund-approval-agent
cp .env.example .env && nano .env           # settings below
docker compose up -d --build
```

In `.env`, set `GEMINI_API_KEY`, `REVIEWERS` (your own passwords), `SECRET_KEY`, and these two for HTTPS:

```bash
COMPOSE_PROFILES=https
SITE_DOMAIN=203-0-113-5.sslip.io     # your domain, or your server's IP address with dashes + .sslip.io
```

Then open `https://<SITE_DOMAIN>/health`. [Caddy](https://caddyserver.com) gets and renews the certificate by itself (see [`Caddyfile`](Caddyfile)). [sslip.io](https://sslip.io) is a free service that turns an IP address into a domain name.

The named volume `refund-data` keeps both databases across restarts, rebuilds and redeploys (`restart: unless-stopped` brings the app back after a reboot). To see a pending refund survive a restart: `docker compose restart app`.

**Requirements for any host:** run the `Dockerfile`, mount a persistent disk at **`/data`**, set secrets as environment variables (never in the image), and point the health check at **`/health`**. The app listens on `$PORT`.

---

## Audit log sample

A real export from three runs: one paid automatically, one edited by Finance, one rejected by Support.

| When (UTC) | Run | Who | Action | Amount | Details |
|---|---|---|---|---:|---|
| 2026-12-02 07:17:26 | `9dff25d34b` | customer | requested | ₹99 | The phone cover arrived broken |
| 2026-12-02 07:17:26 | `9dff25d34b` | agent (rules) | drafted | ₹99 | approve: Item was damaged, wrong or missing, so a full refund is fair. |
| 2026-12-02 07:17:26 | `9dff25d34b` | system | auto_approve | ₹99 | At or below the ₹100 threshold |
| 2026-12-02 07:17:26 | `9dff25d34b` | system | paid | ₹99 | Payment #1 |
| 2026-12-02 07:17:26 | `9816871155` | customer | requested | ₹2,999 | I changed my mind about the jacket |
| 2026-12-02 07:17:26 | `9816871155` | agent (rules) | drafted | ₹1,499.50 | partial: Customer no longer wants the item; 50% refund per policy. |
| 2026-12-02 07:17:26 | `9816871155` | system | sent_for_review | ₹1,499.50 | Above the ₹100 threshold |
| 2026-12-02 07:17:26 | `9816871155` | Priya (Finance) | edited | ₹1,200 | Tags still attached; 40% refund agreed. |
| 2026-12-02 07:17:26 | `9816871155` | system | paid | ₹1,200 | Payment #2 |
| 2026-12-02 07:17:26 | `377695d2d4` | customer | requested | ₹54,990 | The laptop screen is defective |
| 2026-12-02 07:17:26 | `377695d2d4` | agent (rules) | drafted | ₹54,990 | approve: Item was damaged, wrong or missing, so a full refund is fair. |
| 2026-12-02 07:17:26 | `377695d2d4` | system | sent_for_review | ₹54,990 | Above the ₹100 threshold |
| 2026-12-02 07:17:26 | `377695d2d4` | Sam (Support) | rejected | ₹0 | Damage was caused by a drop, not a defect. |

Actors: `customer` (a request from the public page) or a reviewer's name (a request a reviewer entered), `agent (gemini)`, `agent (claude)` or `agent (rules)` (the draft), `system` (automatic steps and payments), or the **signed-in reviewer's name** (human decisions). The full log is at `GET /audit` and on the *Audit log* page.

---

## Local development (without Docker)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
(cd frontend && npm install && npm run build)
.venv/bin/uvicorn main:app --reload --port 8000        # API + UI at http://localhost:8000
.venv/bin/python reset_demo.py --samples                # demo data (safe while the server runs)
```

For live-reloading UI work, also run `cd frontend && npm run dev` and open http://localhost:5173 (API calls are proxied to port 8000).

---

## Project structure

```
config.py            settings from environment / .env
auth.py              reviewer accounts, password hashing, signed sign-in tokens
database.py          SQLite tables and helpers (orders, refund_requests, payments, audit_log)
money.py             rupee formatting (₹12,34,567)
nodes.py             the five graph steps
graph.py             builds the graph + checkpointer; start_refund() and submit_decision()
main.py              FastAPI endpoints; serves the built React UI
reset_demo.py        empties demo data; --samples adds example refunds
frontend/            React (Vite) UI: public customer page + sign-in; reviewer sidebar, queue, refunds, audit log
tests/               pytest suite
Dockerfile           Node stage builds the UI, Python stage runs the app (non-root)
docker-compose.yml   the app + the refund-data volume at /data; optional Caddy for HTTPS
railway.json         Railway settings (use the Dockerfile, check /health)
Caddyfile            HTTPS settings for a public server
AGENTS.md            guidance for AI coding agents working on this repo
```

---

## Design decisions

- **Human-in-the-loop with `interrupt()`:** the gate pauses inside the graph, so the review is part of the agent's own flow, not a side process. The checkpointer makes the pause durable.
- **Never trust the model blindly:** the AI must answer in a fixed JSON schema; amounts are clamped to what can be refunded; a deny means ₹0.
- **Review cannot be skipped:** the gate uses the larger of the requested and drafted amounts.
- **Always works:** if the AI is unavailable, offline rules draft the decision, and the audit log shows which one was used.
- **Accountability:** reviewers sign in, and the audit log records the signed-in account (not a typed name); every step is logged with a UTC timestamp.
- **Four eyes:** a reviewer cannot decide a refund they entered themselves.
- **No double refunds:** refunds already paid for an order are subtracted before deciding; a refund can be decided only once (`409`).
- **No secrets in the repo or image:** keys live in `.env` (git-ignored, docker-ignored) and are read at runtime.
