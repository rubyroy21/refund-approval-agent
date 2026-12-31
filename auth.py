"""
auth.py - reviewer accounts and sign-in tokens.

WHO can sign in
    Reviewer accounts come from the REVIEWERS setting (in .env), for example:
        REVIEWERS=priya:a-long-password:Priya (Finance),sam:another-password:Sam (Finance)
    Each account is  username:password:Display name  and accounts are separated by commas.
    Passwords are turned into a hash as soon as they are read; only the hashes are kept.

    New people can also create their own account on the page (POST /signup). Those are saved
    in the reviewer_accounts table. Set ALLOW_SIGNUP=false to turn this off.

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
import re
import secrets
import time

import config
import database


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


def find_account(username: str):
    """Look in the REVIEWERS setting first, then in the accounts people created themselves."""
    username = username.strip().lower()
    if username in REVIEWERS:
        return REVIEWERS[username]
    row = database.get_reviewer(username)
    if row is None:
        return None
    return {"username": row["username"], "name": row["name"], "salt": row["salt"], "hash": row["password_hash"]}


class AccountTaken(Exception):
    """The username or name already belongs to someone."""


def create_account(username: str, name: str, password: str) -> dict:
    """Save a new reviewer account. Raises ValueError (bad input) or AccountTaken."""
    username = username.strip().lower()
    name = " ".join(name.split())           # tidy up extra spaces
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", username):
        raise ValueError("Username must be 3 to 30 letters, numbers, dots, dashes or underscores.")
    if not 2 <= len(name) <= 60 or not name.isprintable():
        raise ValueError("Your name must be 2 to 60 characters.")
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")

    # The audit log shows names, so nobody may look like another reviewer or like the app itself.
    lower = name.lower()
    if lower in ("system", "customer") or lower.startswith("agent"):
        raise ValueError("Please choose a different name; that one is used by the app.")
    if username in REVIEWERS:
        raise AccountTaken("That username is already taken.")
    if lower in {account["name"].lower() for account in REVIEWERS.values()}:
        raise AccountTaken("Someone already uses that name. Add your surname or team.")

    salt = os.urandom(16)
    if not database.add_reviewer(username, name, salt, _hash(password, salt)):
        raise AccountTaken("That username or name is already taken.")
    return find_account(username)


def check_login(username: str, password: str):
    """Return the account if the username and password match, otherwise None."""
    account = find_account(username)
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
        return find_account(payload["u"])                # None if the account was removed
    except (ValueError, KeyError, TypeError):
        return None
