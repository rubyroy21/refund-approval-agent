"""
auth.py - reviewer accounts and sign-in tokens.

WHO can sign in
    Reviewer accounts come from the REVIEWERS setting (in .env), for example:
        REVIEWERS=priya:a-long-password:Priya (Finance),sam:another-password:Sam (Finance)
    Each account is  username:password:Display name  and accounts are separated by commas.
    Passwords are turned into a hash as soon as they are read; only the hashes are kept.

HOW sign-in works
    1. The reviewer sends their username and password to POST /login.
    2. If they match, the server gives back a TOKEN: a small note saying
       "this is priya, valid until 18:00", plus a signature made with SECRET_KEY.
    3. The page sends that token with every request ("Authorization: Bearer <token>").
       The server checks the signature, so nobody can make up or change a token.

No extra libraries are needed: Python's own hashlib and hmac do the work.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time

import config


def _hash(password: str, salt: bytes) -> bytes:
    # PBKDF2 = a deliberately slow hash, so stolen hashes are hard to guess.
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)


def load_reviewers(text: str) -> dict:
    """Turn the REVIEWERS text into {username: account}. Never keeps the plain password."""
    accounts = {}
    for entry in text.split(","):
        entry = entry.strip()
        if not entry:
            continue
        parts = [p.strip() for p in entry.split(":", 2)]
        if len(parts) != 3 or not all(parts):
            # Only show the username in the error, never the password.
            raise ValueError(f"REVIEWERS entry for '{parts[0]}' must look like username:password:Display name")
        username, password, name = parts
        salt = os.urandom(16)
        accounts[username.lower()] = {
            "username": username.lower(),
            "name": name,
            "salt": salt,
            "hash": _hash(password, salt),
        }
    return accounts


REVIEWERS = load_reviewers(config.REVIEWERS)

# The key that signs tokens. With no SECRET_KEY set, a random one is made at start-up
# (that is safe, but everyone has to sign in again after the server restarts).
_SECRET = (config.SECRET_KEY or secrets.token_hex(32)).encode()


def public_account(account: dict) -> dict:
    """The parts of an account that are safe to send to the page."""
    return {"username": account["username"], "name": account["name"]}


def check_login(username: str, password: str):
    """Return the account if the username and password match, otherwise None."""
    account = REVIEWERS.get(username.strip().lower())
    if account is None:
        _hash(password, b"timing-safety")   # take the same time, so wrong usernames can't be spotted
        return None
    if hmac.compare_digest(_hash(password, account["salt"]), account["hash"]):
        return account
    return None


def _sign(body: str) -> str:
    return hmac.new(_SECRET, body.encode(), hashlib.sha256).hexdigest()


def make_token(username: str, hours: float | None = None) -> str:
    """A signed token for this reviewer that expires after TOKEN_HOURS."""
    hours = config.TOKEN_HOURS if hours is None else hours
    payload = {"u": username, "exp": int(time.time() + hours * 3600)}
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    return f"{body}.{_sign(body)}"


def read_token(token: str):
    """Return the account for a valid, unexpired token, otherwise None."""
    try:
        body, signature = token.split(".")
        if not hmac.compare_digest(signature, _sign(body)):
            return None                                  # changed or made up
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if payload["exp"] < time.time():
            return None                                  # expired
        return REVIEWERS.get(payload["u"])               # None if the account was removed
    except (ValueError, KeyError, TypeError):
        return None
