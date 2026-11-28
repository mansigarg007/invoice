from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Optional

from backend.config import DB_PATH


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path = DB_PATH) -> None:
    with db_session(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS vendors (
                vendor_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                aliases_json TEXT NOT NULL DEFAULT '[]',
                tax_id TEXT NOT NULL,
                payment_terms TEXT NOT NULL DEFAULT 'Net 30',
                status TEXT NOT NULL DEFAULT 'ACTIVE',
                email TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS purchase_orders (
                po_number TEXT PRIMARY KEY,
                vendor_id TEXT NOT NULL REFERENCES vendors(vendor_id),
                description TEXT NOT NULL,
                currency TEXT NOT NULL DEFAULT 'USD',
                subtotal_amount REAL NOT NULL,
                tax_rate_pct REAL NOT NULL DEFAULT 0.0,
                tax_amount REAL NOT NULL DEFAULT 0.0,
                total_amount REAL NOT NULL,
                committed_amount REAL NOT NULL DEFAULT 0.0,
                status TEXT NOT NULL DEFAULT 'OPEN',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS po_line_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                po_number TEXT NOT NULL REFERENCES purchase_orders(po_number) ON DELETE CASCADE,
                description TEXT NOT NULL,
                quantity REAL NOT NULL,
                unit_price REAL NOT NULL,
                line_total REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS invoice_runs (
                run_id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                created_at TEXT NOT NULL,
                invoice_number TEXT,
                invoice_date TEXT,
                vendor_id TEXT,
                vendor_name TEXT,
                po_number TEXT,
                total_amount REAL,
                currency TEXT DEFAULT 'USD',
                decision TEXT NOT NULL,
                decision_reason TEXT NOT NULL,
                executive_summary TEXT NOT NULL,
                vendor_email_draft TEXT,
                total_duration_ms INTEGER NOT NULL DEFAULT 0,
                line_items_json TEXT NOT NULL DEFAULT '[]',
                result_json TEXT NOT NULL,
                hitl_resolved INTEGER NOT NULL DEFAULT 0,
                hitl_action TEXT,
                hitl_note TEXT,
                committed_to_po INTEGER NOT NULL DEFAULT 0
            );
            """
        )


def fetch_all_pos(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT po.*, v.name AS vendor_name, v.status AS vendor_status, v.tax_id AS vendor_tax_id, v.email AS vendor_email
        FROM purchase_orders po
        JOIN vendors v ON po.vendor_id = v.vendor_id
        ORDER BY po.created_at DESC, po.po_number ASC
        """
    ).fetchall()
    pos: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        d["remaining_balance"] = round(d["total_amount"] - d["committed_amount"], 2)
        items = conn.execute(
            "SELECT description, quantity, unit_price, line_total FROM po_line_items WHERE po_number = ? ORDER BY id ASC",
            (d["po_number"],),
        ).fetchall()
        d["line_items"] = [dict(i) for i in items]
        linked = conn.execute(
            """
            SELECT run_id, invoice_number, total_amount, decision, created_at, committed_to_po
            FROM invoice_runs
            WHERE po_number = ?
            ORDER BY created_at DESC
            """,
            (d["po_number"],),
        ).fetchall()
        d["linked_invoices"] = [dict(inv) for inv in linked]
        pos.append(d)
    return pos


def fetch_po_by_number(conn: sqlite3.Connection, po_number: str) -> Optional[dict[str, Any]]:
    row = conn.execute(
        """
        SELECT po.*, v.name AS vendor_name, v.status AS vendor_status, v.tax_id AS vendor_tax_id, v.email AS vendor_email
        FROM purchase_orders po
        JOIN vendors v ON po.vendor_id = v.vendor_id
        WHERE UPPER(po.po_number) = UPPER(?)
        """,
        (po_number.strip(),),
    ).fetchone()
    if not row:
        return None
    d = dict(row)
    d["remaining_balance"] = round(d["total_amount"] - d["committed_amount"], 2)
    items = conn.execute(
        "SELECT description, quantity, unit_price, line_total FROM po_line_items WHERE po_number = ? ORDER BY id ASC",
        (d["po_number"],),
    ).fetchall()
    d["line_items"] = [dict(i) for i in items]
    return d


def fetch_all_vendors(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM vendors ORDER BY vendor_id ASC").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["aliases"] = json.loads(d.pop("aliases_json", "[]"))
        out.append(d)
    return out


def commit_invoice_to_po(conn: sqlite3.Connection, po_number: str, amount: float) -> dict[str, Any]:
    po = fetch_po_by_number(conn, po_number)
    if not po:
        raise ValueError(f"PO {po_number} not found")
    new_committed = round(po["committed_amount"] + amount, 2)
    remaining = round(po["total_amount"] - new_committed, 2)
    if remaining <= 0.01:
        new_status = "FULFILLED"
    elif new_committed > 0:
        new_status = "PARTIALLY_INVOICED"
    else:
        new_status = "OPEN"

    conn.execute(
        "UPDATE purchase_orders SET committed_amount = ?, status = ? WHERE po_number = ?",
        (new_committed, new_status, po["po_number"]),
    )
    return {
        "po_number": po["po_number"],
        "previous_committed": po["committed_amount"],
        "new_committed": new_committed,
        "remaining_balance": max(0.0, remaining),
        "new_status": new_status,
    }
