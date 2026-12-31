"""
conftest.py - shared setup that pytest runs before the tests.

The tests must NEVER touch the real demo databases, and must not call the
real AI (that would cost money and give different answers each time).
So BEFORE any app code is imported, we point the settings at a temporary
folder and switch the AI to the offline rules.
"""
import os
import tempfile

_test_dir = tempfile.mkdtemp(prefix="refund-tests-")
os.environ["DATABASE_PATH"] = os.path.join(_test_dir, "refunds.db")
os.environ["CHECKPOINT_PATH"] = os.path.join(_test_dir, "checkpoints.db")
os.environ["AI_MODE"] = "rules"
os.environ["REFUND_THRESHOLD"] = "100"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
# Two made-up reviewer accounts that exist only while the tests run.
os.environ["REVIEWERS"] = "priya:test-pass-priya:Priya (Finance),sam:test-pass-sam:Sam (Finance)"
os.environ["ALLOW_SIGNUP"] = "true"
os.environ["SECRET_KEY"] = "test-secret-key"

import pytest  # noqa: E402

import database  # noqa: E402  (must be imported after the settings above)


@pytest.fixture(autouse=True)
def clean_database():
    """Every test starts with empty tables and the 6 sample orders."""
    database.init_db()
    database.clear_all_data()
    yield


def audit_actions(run_id):
    """Helper: the audit log actions for one run, oldest first."""
    return [a["action"] for a in reversed(database.list_audit()) if a["run_id"] == run_id]
