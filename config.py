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

# API keys for the AI that drafts refund decisions. You only need ONE of them.
# If both are empty, the app uses simple rules instead, so the demo still works offline.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()        # Google Gemini (has a free tier)
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()  # Anthropic Claude

# Which model to use from each company.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-helium")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")

# The SQLite database file that holds our mock tables.
DATABASE_PATH = os.getenv("DATABASE_PATH", "refunds.db")

# AI_MODE can be:
#   "auto"   - Gemini if its key is set, else Claude if its key is set, else the rules (default)
#   "gemini" - always use Gemini
#   "claude" - always use Claude
#   "rules"  - always use the offline rules (handy for a demo with no internet)
AI_MODE = os.getenv("AI_MODE", "auto").strip().lower()


def choose_ai(mode, gemini_key, claude_key):
    """Decide who drafts the decisions: "gemini", "claude" or "rules"."""
    if mode in ("gemini", "claude", "rules"):
        return mode
    if gemini_key:
        return "gemini"
    if claude_key:
        return "claude"
    return "rules"


AI_PROVIDER = choose_ai(AI_MODE, GEMINI_API_KEY, ANTHROPIC_API_KEY)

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
