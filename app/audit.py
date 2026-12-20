"""Local SQLite metadata store; no invoice payloads or credentials are retained."""
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parents[1] / 'data' / 'transactions.db'


def connect():
    path = Path(os.getenv('ERP_DB_PATH') or DEFAULT_DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute('''CREATE TABLE IF NOT EXISTS transactions (
            correlation_id TEXT PRIMARY KEY, created_at TEXT NOT NULL,
            source TEXT NOT NULL, status TEXT NOT NULL, http_status INTEGER NOT NULL,
            error_code TEXT, duration_ms INTEGER NOT NULL)''')
        conn.execute("""CREATE TABLE IF NOT EXISTS incident_reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT, correlation_id TEXT NOT NULL,
            reviewed_at TEXT NOT NULL, decision TEXT NOT NULL CHECK(decision IN ('reviewed','needs_investigation'))
        )""")
        conn.execute('CREATE INDEX IF NOT EXISTS reviews_by_transaction ON incident_reviews(correlation_id, id)')
        conn.commit()
        return conn
    except Exception:
        conn.close()
        raise


def record(correlation_id, source, status, http_status, error_code, duration_ms):
    conn = connect()
    try:
        with conn:
            conn.execute('INSERT INTO transactions VALUES (?, ?, ?, ?, ?, ?, ?)',
                         (correlation_id, datetime.now(timezone.utc).isoformat(), source,
                          status, http_status, error_code, duration_ms))
    finally:
        conn.close()


def recent(limit):
    conn = connect()
    try:
        return [dict(row) for row in conn.execute(
            'SELECT * FROM transactions ORDER BY created_at DESC, correlation_id DESC LIMIT ?', (limit,))]
    finally:
        conn.close()


def dashboard_snapshot(limit=100):
    """Consistent snapshot of all recorded outcomes and the latest metadata rows."""
    conn = connect()
    try:
        conn.execute('BEGIN')
        totals = dict(conn.execute('''SELECT COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN status = 'transformed' THEN 1 ELSE 0 END), 0) AS transformed,
            COALESCE(SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END), 0) AS failed,
            ROUND(AVG(duration_ms), 1) AS avg_duration_ms FROM transactions''').fetchone())
        errors = [dict(r) for r in conn.execute('''SELECT error_code, COUNT(*) AS count
            FROM transactions WHERE status = 'failed' GROUP BY error_code
            ORDER BY count DESC, error_code''')]
        rows = [dict(r) for r in conn.execute('''SELECT t.*, (SELECT decision FROM incident_reviews r WHERE r.correlation_id=t.correlation_id ORDER BY r.id DESC LIMIT 1) AS review_status FROM transactions t
            ORDER BY created_at DESC, correlation_id DESC LIMIT ?''', (limit,))]
        return {'metrics': totals, 'errors': errors, 'transactions': rows, 'limit': limit}
    finally:
        conn.close()


def lookup(correlation_id):
    conn = connect()
    try:
        row = conn.execute('SELECT * FROM transactions WHERE correlation_id = ?', (correlation_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()



def add_review(correlation_id, decision):
    conn = connect()
    try:
        with conn:
            row = conn.execute('SELECT status FROM transactions WHERE correlation_id=?', (correlation_id,)).fetchone()
            if not row:
                return 'missing'
            if row['status'] != 'failed':
                return 'not_failed'
            conn.execute('INSERT INTO incident_reviews(correlation_id, reviewed_at, decision) VALUES(?,?,?)',
                         (correlation_id, datetime.now(timezone.utc).isoformat(), decision))
        return 'recorded'
    finally:
        conn.close()
