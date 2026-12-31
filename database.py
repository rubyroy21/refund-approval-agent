"""
database.py - our pretend ("mock") store database.

We use SQLite: a real database that lives in ONE file (refunds.db).
There is no server to install; Python includes it.

Tables:
  orders           - the store's orders (we fill it with sample data)
  refund_requests  - one row per agent run, so we can list what is pending
  payments         - refunds that were actually paid out
  audit_log        - who decided what, and when (for Finance)
  reviewer_accounts - people who signed up on the page (password hashes, never passwords)
"""
import sqlite3
from datetime import datetime, timezone

import config

# Sample orders so the demo has something to look up.
# Customers are made up. Amounts are in Indian rupees (INR).
# With the default ₹100 threshold, the first, third and fifth orders can be
# refunded automatically; the others need a human reviewer.
SAMPLE_ORDERS = [
    # order_id, customer,       email,               product,          amount, order_date
    ("1001", "Asha Mehta",   "asha@example.com",   "Phone cover",        99.00, "2026-11-20"),
    ("1002", "Rohan Verma",  "rohan@example.com",  "Winter jacket",    2999.00, "2026-11-18"),
    ("1003", "Meera Iyer",   "meera@example.com",  "USB-C cable",        89.00, "2026-11-25"),
    ("1004", "Arjun Nair",   "arjun@example.com",  "Laptop",          54990.00, "2026-11-10"),
    ("1005", "Kavya Reddy",  "kavya@example.com",  "Paperback book",     75.00, "2026-11-28"),
    ("1006", "Vikram Singh", "vikram@example.com", "Smartwatch",       3499.00, "2026-11-22"),
]


def now():
    """The current time as text, e.g. 2026-12-02T10:30:00+00:00 (UTC)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_connection():
    """Open the database. Rows come back like dictionaries: row["amount"]."""
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create the tables (if missing) and add the sample orders once."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id      TEXT PRIMARY KEY,
                customer_name TEXT NOT NULL,
                customer_email TEXT NOT NULL,
                product       TEXT NOT NULL,
                amount_paid   REAL NOT NULL,
                order_date    TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS refund_requests (
                run_id           TEXT PRIMARY KEY,
                order_id         TEXT NOT NULL,
                customer_reason  TEXT NOT NULL,
                requested_amount REAL NOT NULL,
                status           TEXT NOT NULL,   -- running / pending_review / completed / rejected / failed
                draft_decision   TEXT,            -- approve / partial / deny (from the AI)
                draft_amount     REAL,
                draft_reason     TEXT,
                final_amount     REAL,
                customer_message TEXT,
                requested_by     TEXT,            -- reviewer username if a reviewer entered it, else NULL
                created_at       TEXT NOT NULL,
                updated_at       TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS payments (
                payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id     TEXT NOT NULL,
                order_id   TEXT NOT NULL,
                amount     REAL NOT NULL,
                reason     TEXT NOT NULL,
                paid_at    TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id     TEXT NOT NULL,
                actor      TEXT NOT NULL,   -- "agent", "system" or the reviewer's name
                action     TEXT NOT NULL,   -- e.g. drafted, auto_approved, approved, edited, rejected, paid
                amount     REAL,
                details    TEXT,
                created_at TEXT NOT NULL
            );

            -- COLLATE NOCASE + UNIQUE: "Priya" and "priya" count as the same name.
            CREATE TABLE IF NOT EXISTS reviewer_accounts (
                username      TEXT PRIMARY KEY COLLATE NOCASE,
                name          TEXT NOT NULL UNIQUE COLLATE NOCASE,
                salt          BLOB NOT NULL,
                password_hash BLOB NOT NULL,
                created_at    TEXT NOT NULL
            );
            """
        )
        # Databases made before reviewer login don't have the requested_by column yet: add it.
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(refund_requests)")]
        if "requested_by" not in columns:
            conn.execute("ALTER TABLE refund_requests ADD COLUMN requested_by TEXT")
        # INSERT OR IGNORE = skip orders that are already there.
        conn.executemany(
            "INSERT OR IGNORE INTO orders VALUES (?, ?, ?, ?, ?, ?)", SAMPLE_ORDERS
        )


def clear_all_data(keep_accounts=False):
    """Empty every table in refunds.db AND checkpoints.db, then add the sample orders back.
    keep_accounts=True leaves the people who signed up (reset_demo.py uses it).
    Used by reset_demo.py and the tests. The files are never deleted, because a
    running server keeps them open."""
    for path in (config.DATABASE_PATH, config.CHECKPOINT_PATH):
        with sqlite3.connect(path) as conn:
            tables = [row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            for table in tables:
                if keep_accounts and table == "reviewer_accounts":
                    continue
                conn.execute(f'DELETE FROM "{table}"')
    init_db()


# ---------- Reviewer accounts (people who signed up) ----------

def add_reviewer(username, name, salt, password_hash):
    """Save a new account. Returns False if the username or name is already taken."""
    try:
        with get_connection() as conn:
            conn.execute("INSERT INTO reviewer_accounts VALUES (?, ?, ?, ?, ?)",
                         (username, name, salt, password_hash, now()))
        return True
    except sqlite3.IntegrityError:
        return False


def get_reviewer(username):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM reviewer_accounts WHERE username = ?", (username,)).fetchone()
    return dict(row) if row else None


# ---------- Orders ----------

def get_order(order_id):
    """Find one order. Returns a dict, or None if it does not exist."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
    return dict(row) if row else None


def list_orders():
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM orders ORDER BY order_id").fetchall()
    return [dict(r) for r in rows]


def total_refunded(order_id):
    """How much has already been refunded for this order (stops double refunds)."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM payments WHERE order_id = ?",
            (order_id,),
        ).fetchone()
    return row["total"]


# ---------- Refund requests (one per agent run) ----------

def create_request(run_id, order_id, reason, amount, requested_by=None):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO refund_requests
               (run_id, order_id, customer_reason, requested_amount, status, requested_by, created_at, updated_at)
               VALUES (?, ?, ?, ?, 'running', ?, ?, ?)""",
            (run_id, order_id, reason, amount, requested_by, now(), now()),
        )


def update_request(run_id, **fields):
    """Change some columns of a request, e.g. update_request(id, status="completed")."""
    fields["updated_at"] = now()
    columns = ", ".join(f"{name} = ?" for name in fields)
    with get_connection() as conn:
        conn.execute(
            f"UPDATE refund_requests SET {columns} WHERE run_id = ?",
            (*fields.values(), run_id),
        )


def get_request(run_id):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM refund_requests WHERE run_id = ?", (run_id,)).fetchone()
    return dict(row) if row else None


def list_requests(status=None):
    """All requests, newest first. Pass status="pending_review" to filter."""
    query = """SELECT r.*, o.customer_name, o.product, o.amount_paid
               FROM refund_requests r LEFT JOIN orders o ON o.order_id = r.order_id"""
    params = ()
    if status:
        query += " WHERE r.status = ?"
        params = (status,)
    query += " ORDER BY r.created_at DESC, r.rowid DESC"  # rowid breaks ties within the same second
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


# ---------- Payments ----------

def record_payment(run_id, order_id, amount, reason):
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO payments (run_id, order_id, amount, reason, paid_at) VALUES (?, ?, ?, ?, ?)",
            (run_id, order_id, amount, reason, now()),
        )
    return cur.lastrowid


def list_payments():
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM payments ORDER BY paid_at DESC").fetchall()
    return [dict(r) for r in rows]


# ---------- Audit log ----------

def add_audit(run_id, actor, action, amount=None, details=""):
    """Write one line to the audit log: who did what, and when."""
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO audit_log (run_id, actor, action, amount, details, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (run_id, actor, action, amount, details, now()),
        )


def list_audit():
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


# ---------- Numbers for the top of the page ----------

def get_stats():
    with get_connection() as conn:
        pending = conn.execute(
            "SELECT COUNT(*) FROM refund_requests WHERE status = 'pending_review'"
        ).fetchone()[0]
        paid_count, paid_total = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(amount), 0) FROM payments"
        ).fetchone()
    return {"pending": pending, "paid_count": paid_count, "paid_total": paid_total}
