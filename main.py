"""
main.py - the web server (FastAPI).

Endpoints from the brief:
    POST /refunds                  start a new refund run                 (anyone: customers use this)
    GET  /refunds/pending          runs waiting for a human decision      (reviewers only)
    POST /refunds/{id}/decision    approve, edit or reject a waiting run  (reviewers only)

Sign-in:
    POST /signup                   create a reviewer account -> a sign-in token
    POST /login                    username + password -> a sign-in token
    GET  /me                       who is signed in                       (reviewers only)

Extra endpoints:
    GET  /health                   "is the app alive?" (used by Docker and the host)
    GET  /config                   threshold and AI mode, for the page    (anyone)
    GET  /refunds/{id}/status      a customer checks their own refund     (anyone with the reference)
    GET  /refunds, /refunds/{id}   every run / one run                    (reviewers only)
    GET  /audit                    who decided what, and when             (reviewers only)
    GET  /orders, /stats           data for the reviewer pages            (reviewers only)

"Reviewers only" means the request must carry a valid token:  Authorization: Bearer <token>
Without one the server answers 401.

Try them all at http://localhost:8000/docs  (use the "Authorize" button after POST /login)
Run it with:   .venv/bin/uvicorn main:app --reload
"""
from pathlib import Path
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import auth
import config
import database
import graph

app = FastAPI(title="Refund Approval Agent")

# Create the tables and sample orders when the server starts.
database.init_db()


# ---------------------------------------------------------------------------
# Who is calling? These two small functions read the sign-in token.
# FastAPI runs them before an endpoint when the endpoint asks for them with Depends(...).
# ---------------------------------------------------------------------------
bearer = HTTPBearer(auto_error=False)   # reads "Authorization: Bearer <token>" if it is there


def signed_in_reviewer(credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer)) -> dict:
    """Reviewers-only endpoints use this: no valid token -> 401."""
    account = auth.read_token(credentials.credentials) if credentials else None
    if account is None:
        raise HTTPException(status_code=401, detail="Please sign in as a reviewer.",
                            headers={"WWW-Authenticate": "Bearer"})
    return account


def maybe_reviewer(credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer)) -> Optional[dict]:
    """Public endpoints use this: the account if a reviewer is signed in, otherwise None."""
    return auth.read_token(credentials.credentials) if credentials else None


# ---------------------------------------------------------------------------
# Request bodies. Pydantic checks the input for us and returns a clear
# error (HTTP 422) if something is missing or the wrong type.
# ---------------------------------------------------------------------------
class RefundRequest(BaseModel):
    order_id: str = Field(min_length=1, examples=["1002"])
    reason: str = Field(min_length=1, max_length=1000, examples=["I changed my mind"])
    amount: float = Field(gt=0, examples=[250])


class Decision(BaseModel):
    # Who decided is NOT sent in the body any more: it is the signed-in reviewer.
    action: Literal["approve", "edit", "reject"]
    amount: Optional[float] = Field(default=None, ge=0, description="New amount (for edit)")
    reason: Optional[str] = Field(default=None, max_length=1000, description="New reason (edit or reject)")


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)


class SignUp(BaseModel):
    name: str = Field(max_length=100, examples=["Asha (Finance)"])
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)


# What a customer is allowed to see about their refund (not the agent's notes).
CUSTOMER_FIELDS = ("run_id", "order_id", "status", "requested_amount", "final_amount",
                   "customer_message", "created_at")


def customer_view(request: dict) -> dict:
    return {key: request.get(key) for key in CUSTOMER_FIELDS}


# ---------------------------------------------------------------------------
# Sign-in
# ---------------------------------------------------------------------------
@app.post("/login")
def login(body: Login):
    """Swap a reviewer's username and password for a sign-in token."""
    account = auth.check_login(body.username, body.password)
    if account is None:
        raise HTTPException(status_code=401, detail="Wrong username or password.")
    return {"token": auth.make_token(account["username"]), **auth.public_account(account)}


@app.post("/signup", status_code=201)
def signup(body: SignUp):
    """Create a reviewer account and sign in straight away."""
    if not config.ALLOW_SIGNUP:
        raise HTTPException(status_code=403, detail="Creating accounts is turned off.")
    try:
        account = auth.create_account(body.username, body.name, body.password)
    except auth.AccountTaken as err:
        raise HTTPException(status_code=409, detail=str(err))
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err))
    return {"token": auth.make_token(account["username"]), **auth.public_account(account)}


@app.get("/me")
def me(reviewer: dict = Depends(signed_in_reviewer)):
    """Who is signed in (the page uses this to check a saved token still works)."""
    return auth.public_account(reviewer)


# ---------------------------------------------------------------------------
# The three endpoints from the brief
# ---------------------------------------------------------------------------
@app.post("/refunds", status_code=201)
def create_refund(body: RefundRequest, reviewer: Optional[dict] = Depends(maybe_reviewer)):
    """Start the agent. Small refunds finish straight away; big ones come back as pending_review.

    Customers get a short answer (status, amount, message). A signed-in reviewer gets the
    full row, including what the agent suggested.
    """
    result = graph.start_refund(body.order_id.strip(), body.reason.strip(), body.amount, requested_by=reviewer)
    return result if reviewer else customer_view(result)


@app.get("/refunds/pending")
def pending_refunds(reviewer: dict = Depends(signed_in_reviewer)):
    """Every run that is paused at the gate, waiting for a human."""
    return database.list_requests(status="pending_review")


@app.post("/refunds/{run_id}/decision")
def decide_refund(run_id: str, body: Decision, reviewer: dict = Depends(signed_in_reviewer)):
    """A reviewer approves, edits or rejects. This resumes the paused graph.
    The audit log records the signed-in reviewer's name."""
    if body.action == "edit" and body.amount is None:
        raise HTTPException(status_code=422, detail="An edit needs a new amount.")
    try:
        return graph.submit_decision(run_id, body.action, reviewer["name"],
                                     amount=body.amount, reason=body.reason,
                                     reviewer_username=reviewer["username"])
    except LookupError as err:      # no such refund
        raise HTTPException(status_code=404, detail=str(err))
    except PermissionError as err:  # the reviewer asked for this refund themselves
        raise HTTPException(status_code=403, detail=str(err))
    except ValueError as err:       # e.g. already decided
        raise HTTPException(status_code=409, detail=str(err))


# ---------------------------------------------------------------------------
# Health check (public: Docker and the host call it)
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
# Public: settings for the page, and a customer's own refund status
# ---------------------------------------------------------------------------
@app.get("/config")
def get_config():
    """Tell the page which settings we are using (never the API key or any password)."""
    return {
        "threshold": config.REFUND_THRESHOLD,
        "ai_mode": {"gemini": "Gemini", "claude": "Claude", "rules": "Offline rules"}[config.AI_PROVIDER],
        "model": {"gemini": config.GEMINI_MODEL, "claude": config.CLAUDE_MODEL, "rules": None}[config.AI_PROVIDER],
        "reviewers_configured": bool(auth.REVIEWERS),
        "signup_enabled": config.ALLOW_SIGNUP,
    }


@app.get("/refunds/{run_id}/status")
def refund_status(run_id: str):
    """A customer checks their refund with the reference they were given."""
    request = database.get_request(run_id)
    if request is None:
        raise HTTPException(status_code=404, detail="No refund with that reference.")
    return customer_view(request)


# ---------------------------------------------------------------------------
# Reviewers only: data for the reviewer pages
# ---------------------------------------------------------------------------
@app.get("/refunds")
def all_refunds(reviewer: dict = Depends(signed_in_reviewer)):
    """Every refund run, newest first, with its current status."""
    return database.list_requests()


@app.get("/refunds/{run_id}")
def one_refund(run_id: str, reviewer: dict = Depends(signed_in_reviewer)):
    request = database.get_request(run_id)
    if request is None:
        raise HTTPException(status_code=404, detail=f"No refund with id {run_id}")
    return request


@app.get("/audit")
def audit_log(reviewer: dict = Depends(signed_in_reviewer)):
    """The audit log, newest first: who decided what, and when."""
    return database.list_audit()


@app.get("/orders")
def get_orders(reviewer: dict = Depends(signed_in_reviewer)):
    """The mock orders table (it has customer names, so reviewers only)."""
    return database.list_orders()


@app.get("/stats")
def get_stats(reviewer: dict = Depends(signed_in_reviewer)):
    """Quick numbers for the top of the review queue."""
    return database.get_stats()


# ---------------------------------------------------------------------------
# The React page. `npm run build` (in frontend/) creates frontend/dist,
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
