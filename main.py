"""
main.py - the web server (FastAPI).

Endpoints from the brief:
    POST /refunds                  start a new refund run
    GET  /refunds/pending          runs waiting for a human decision
    POST /refunds/{id}/decision    approve, edit or reject a waiting run

Extra endpoints:
    GET  /health                   "is the app alive?" (used by Docker and the host)
    GET  /refunds                  every run, newest first
    GET  /refunds/{id}             one run
    GET  /audit                    the audit log (who decided what, and when)
    GET  /orders, /stats, /config  data for the reviewer page

Try them all at http://localhost:8000/docs
Run it with:   .venv/bin/uvicorn main:app --reload
"""
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import config
import database
import graph

app = FastAPI(title="Refund Approval Agent")

# Create the tables and sample orders when the server starts.
database.init_db()


# ---------------------------------------------------------------------------
# Request bodies. Pydantic checks the input for us and returns a clear
# error (HTTP 422) if something is missing or the wrong type.
# ---------------------------------------------------------------------------
class RefundRequest(BaseModel):
    order_id: str = Field(min_length=1, examples=["1002"])
    reason: str = Field(min_length=1, max_length=1000, examples=["I changed my mind"])
    amount: float = Field(gt=0, examples=[250])


class Decision(BaseModel):
    action: Literal["approve", "edit", "reject"]
    reviewer: str = Field(min_length=1, max_length=100, examples=["Priya (Finance)"],
                          description="Who is deciding - saved in the audit log")
    amount: Optional[float] = Field(default=None, ge=0, description="New amount (for edit)")
    reason: Optional[str] = Field(default=None, max_length=1000, description="New reason (edit or reject)")


# ---------------------------------------------------------------------------
# The three endpoints from the brief
# ---------------------------------------------------------------------------
@app.post("/refunds", status_code=201)
def create_refund(body: RefundRequest):
    """Start the agent. Small refunds finish straight away; big ones come back as pending_review."""
    return graph.start_refund(body.order_id.strip(), body.reason.strip(), body.amount)


@app.get("/refunds/pending")
def pending_refunds():
    """Every run that is paused at the gate, waiting for a human."""
    return database.list_requests(status="pending_review")


@app.post("/refunds/{run_id}/decision")
def decide_refund(run_id: str, body: Decision):
    """A reviewer approves, edits or rejects. This resumes the paused graph."""
    if body.action == "edit" and body.amount is None:
        raise HTTPException(status_code=422, detail="An edit needs a new amount.")
    try:
        return graph.submit_decision(run_id, body.action, body.reviewer.strip(),
                                     amount=body.amount, reason=body.reason)
    except LookupError as err:   # no such refund
        raise HTTPException(status_code=404, detail=str(err))
    except ValueError as err:    # e.g. already decided
        raise HTTPException(status_code=409, detail=str(err))


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@app.get("/health")
def health():
    """Returns 200 when the app and its database are working, 503 otherwise."""
    try:
        with database.get_connection() as conn:
            conn.execute("SELECT 1")
    except Exception:
        raise HTTPException(status_code=503, detail="database unavailable")
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Extra read-only endpoints for the reviewer page
# ---------------------------------------------------------------------------
@app.get("/refunds")
def all_refunds():
    """Every refund run, newest first, with its current status."""
    return database.list_requests()


@app.get("/refunds/{run_id}")
def one_refund(run_id: str):
    request = database.get_request(run_id)
    if request is None:
        raise HTTPException(status_code=404, detail=f"No refund with id {run_id}")
    return request


@app.get("/audit")
def audit_log():
    """The audit log, newest first: who decided what, and when."""
    return database.list_audit()


@app.get("/orders")
def get_orders():
    """The mock orders table, so the page can show which order ids exist."""
    return database.list_orders()


@app.get("/stats")
def get_stats():
    """Quick numbers for the top of the page."""
    return database.get_stats()


@app.get("/config")
def get_config():
    """Tell the page which settings we are using (never the API key itself)."""
    return {
        "threshold": config.REFUND_THRESHOLD,
        "ai_mode": "Claude" if config.USE_REAL_AI else "Offline rules",
        "model": config.CLAUDE_MODEL if config.USE_REAL_AI else None,
    }


# ---------------------------------------------------------------------------
# The React reviewer page. `npm run build` (in frontend/) creates frontend/dist,
# and FastAPI hands those files to the browser.
# ---------------------------------------------------------------------------
FRONTEND_DIST = Path(__file__).parent / "frontend" / "dist"

if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")


@app.get("/", include_in_schema=False)
def review_page():
    index = FRONTEND_DIST / "index.html"
    if index.exists():
        # "no-cache" = always ask the server for the newest index.html, so a new
        # build shows up right away. (The JS/CSS files have unique names per build.)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return HTMLResponse("<h1>Frontend not built yet</h1>"
                        "<p>Run: <code>cd frontend &amp;&amp; npm install &amp;&amp; npm run build</code>, "
                        "then restart the server.</p>", status_code=503)
