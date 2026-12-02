# Refund Approval Agent

An AI agent that drafts refund decisions for an online store in India.
**Small refunds are paid automatically. Anything above a set amount (default ₹100) pauses and waits for a person** to approve, edit or reject it.
Every step is written to an audit log, so Finance can see who decided what, and when.

Built with **LangGraph** (agent graph with human-in-the-loop), **Claude** (decision drafting), **FastAPI** (API), **React** (reviewer UI) and **SQLite** (mock data, audit log and graph checkpoints), packaged with **Docker**.

---

## Contents

- [Architecture](#architecture)
- [Run it with Docker](#run-it-with-docker)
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

    claude["Claude API<br/>claude-opus-5-5"]

    reviewer --> ui --> api
    customer --> api
    api --> graph
    graph -- "assess: draft decision" --> claude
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
| `assess` | `nodes.py` | Claude drafts a decision (`approve`, `partial` or `deny`), an amount and a short reason, as structured JSON. Without an API key (or if the call fails) a rule-based fallback is used. The amount is always clamped to what can be refunded. |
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
cp .env.example .env        # optional: add your ANTHROPIC_API_KEY here
docker compose up --build
```

Open **http://localhost:8000**. Health check: **http://localhost:8000/health** → `{"status":"ok"}`.

- No API key? It still works: decisions are drafted by the built-in offline rules (the sidebar shows *Offline rules*).
- Add demo data: `docker compose exec app python reset_demo.py --samples`
- Stop: `docker compose down` (data is kept). `docker compose down -v` **deletes** the data volume.
- Use another port: `APP_PORT=8080 docker compose up --build`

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
| `ANTHROPIC_API_KEY` | *(empty)* | Claude API key. Empty = offline rules. Never commit it. |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Model that drafts decisions. |
| `AI_MODE` | `auto` | `auto` (Claude if a key is set), `claude`, or `rules` (always offline). |
| `DATABASE_PATH` | `refunds.db` (`/data/refunds.db` in Docker) | Orders, payments, requests and audit log. |
| `CHECKPOINT_PATH` | `checkpoints.db` (`/data/checkpoints.db` in Docker) | LangGraph checkpoints (paused runs). |
| `PORT` | `8000` | Port inside the container (hosting services often set this). |
| `APP_PORT` | `8000` | Port on your computer for `docker compose`. |

---

## API

Interactive docs: **http://localhost:8000/docs**

| Method | Path | Description |
|---|---|---|
| `POST` | `/refunds` | Start a run. Body: `{"order_id": "1002", "reason": "...", "amount": 2999}`. Returns `completed`, `rejected` or `pending_review`. |
| `GET` | `/refunds/pending` | Runs waiting for a human decision. |
| `POST` | `/refunds/{id}/decision` | Resume a paused run. Body: `{"action": "approve" \| "edit" \| "reject", "reviewer": "Priya", "amount": 1200, "reason": "..."}`. `amount` is required for `edit`. |
| `GET` | `/health` | `{"status": "ok"}` when the app and database work. |
| `GET` | `/refunds`, `/refunds/{id}` | All runs / one run. |
| `GET` | `/audit` | Audit log, newest first. |
| `GET` | `/orders`, `/stats`, `/config` | Data for the UI (`/config` never returns the API key). |

Errors: `422` invalid input, `404` unknown refund id, `409` refund already decided.

```bash
# start a refund that needs review
curl -X POST localhost:8000/refunds -H 'content-type: application/json' \
     -d '{"order_id":"1002","reason":"I changed my mind","amount":2999}'

# approve it
curl -X POST localhost:8000/refunds/<run_id>/decision -H 'content-type: application/json' \
     -d '{"action":"approve","reviewer":"Priya (Finance)"}'
```

---

## Run the tests

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest -v
```

51 tests, about 2 seconds. They use a temporary database and the offline rules, so they never touch your data and never call the paid API.

| File | Covers |
|---|---|
| `tests/test_nodes.py` | Each graph step: order lookup, rule decisions, AI amount clamping, fallback when Claude fails, customer messages. |
| `tests/test_graph.py` | Auto refunds, pausing at the gate, approve / edit / reject, threshold from config, no double refunds, **pending refund survives a restart**. |
| `tests/test_api.py` | Every endpoint, including `422`, `404` and `409` responses. |
| `tests/test_money.py` | Rupee formatting with Indian digit grouping (₹1,00,000). |

---

## Deploy

The app is one Docker image. Any host that can run `docker compose up` with a persistent disk works.

**On a Linux server (VM):**

```bash
# on the server, with Docker installed
git clone https://github.com/rubyroy21/refund-approval-agent.git
cd refund-approval-agent
cp .env.example .env && nano .env      # set ANTHROPIC_API_KEY and REFUND_THRESHOLD
docker compose up -d --build
curl localhost:8000/health
```

The named volume `refund-data` keeps both databases across restarts, rebuilds and redeploys (`restart: unless-stopped` brings the app back after a reboot). Put the app behind HTTPS (for example with Caddy or the host's load balancer).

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

Actors: `customer` (the request), `agent (claude)` or `agent (rules)` (the draft), `system` (automatic steps and payments), or the **reviewer's name** (human decisions). The full log is at `GET /audit` and on the *Audit log* page.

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
database.py          SQLite tables and helpers (orders, refund_requests, payments, audit_log)
money.py             rupee formatting (₹12,34,567)
nodes.py             the five graph steps
graph.py             builds the graph + checkpointer; start_refund() and submit_decision()
main.py              FastAPI endpoints; serves the built React UI
reset_demo.py        empties demo data; --samples adds example refunds
frontend/            React (Vite) reviewer UI: sidebar, review queue, new request, refunds, audit log
tests/               pytest suite
Dockerfile           Node stage builds the UI, Python stage runs the app (non-root)
docker-compose.yml   one service + the refund-data volume at /data
AGENTS.md            guidance for AI coding agents working on this repo
```

---

## Design decisions

- **Human-in-the-loop with `interrupt()`:** the gate pauses inside the graph, so the review is part of the agent's own flow, not a side process. The checkpointer makes the pause durable.
- **Never trust the model blindly:** Claude must answer in a fixed JSON schema; amounts are clamped to what can be refunded; a deny means ₹0.
- **Review cannot be skipped:** the gate uses the larger of the requested and drafted amounts.
- **Always works:** if Claude is unavailable, offline rules draft the decision, and a server-side fallback model is used if the main model declines.
- **Accountability:** a decision requires a reviewer name (enforced by both the UI and the API); every step is in the audit log with a UTC timestamp.
- **No double refunds:** refunds already paid for an order are subtracted before deciding; a refund can be decided only once (`409`).
- **No secrets in the repo or image:** keys live in `.env` (git-ignored, docker-ignored) and are read at runtime.
