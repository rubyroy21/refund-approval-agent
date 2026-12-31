"""
config.py - all the settings for the app live in ONE place.

Values are read from the .env file (or environment variables).
If a value is missing, we use a sensible default.
"""
import os

from dotenv import load_dotenv

# Read the .env file (if there is one) into environment variables.
load_dotenv()

# Refunds ABOVE this amount must be approved by a human.
# Refunds at or below it go out automatically.
REFUND_THRESHOLD = float(os.getenv("REFUND_THRESHOLD", "100"))

# Your Anthropic API key. If it is empty, the app uses a simple
# rule-based "fake AI" instead, so the demo still works offline.
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Which Claude model drafts the refund decision.
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")

# The SQLite database file that holds our mock tables.
DATABASE_PATH = os.getenv("DATABASE_PATH", "refunds.db")

# AI_MODE can be:
#   "auto"   - use Claude if an API key is set, otherwise the rules (default)
#   "claude" - always use Claude
#   "rules"  - always use the offline rules (handy for a demo with no internet)
AI_MODE = os.getenv("AI_MODE", "auto").lower()

# True when we should use the real AI model.
USE_REAL_AI = AI_MODE == "claude" or (AI_MODE == "auto" and bool(ANTHROPIC_API_KEY))

# Where LangGraph saves paused runs, so they survive a server restart.
CHECKPOINT_PATH = os.getenv("CHECKPOINT_PATH", "checkpoints.db")

# Reviewer accounts: the people who may sign in and approve, edit or reject refunds.
# Format:  username:password:Display name  - separate several accounts with commas.
# Set this in .env (never in the code). With no accounts, nobody can sign in.
REVIEWERS = os.getenv("REVIEWERS", "")

# May new people create their own reviewer account on the page? "false" turns it off,
# and then only the REVIEWERS accounts above can sign in.
ALLOW_SIGNUP = os.getenv("ALLOW_SIGNUP", "true").strip().lower() in ("true", "1", "yes")

# A long random secret used to sign sign-in tokens. If it is empty, a random one is
# made each time the server starts (then everyone must sign in again after a restart).
SECRET_KEY = os.getenv("SECRET_KEY", "")

# How many hours a sign-in lasts before the reviewer must sign in again.
TOKEN_HOURS = float(os.getenv("TOKEN_HOURS", "8"))
