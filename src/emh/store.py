"""Local stand-in for four enterprise systems. One SQLite file, four schemas."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "hub.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS employees (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  personal_email TEXT NOT NULL,
  department TEXT NOT NULL,
  title TEXT NOT NULL,
  manager_id INTEGER,
  salary_band TEXT NOT NULL,
  status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS accounts (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  owner_id INTEGER NOT NULL,
  arr INTEGER NOT NULL,
  stage TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tickets (
  id INTEGER PRIMARY KEY,
  requester TEXT NOT NULL,
  subject TEXT NOT NULL,
  priority TEXT NOT NULL,
  status TEXT NOT NULL,
  assignee_id INTEGER
);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY,
  channel TEXT NOT NULL,
  author TEXT NOT NULL,
  text TEXT NOT NULL
);
"""

SEED = {
    "employees": [
        (1, "Amina Cole", "amina@firm.test", "Support", "Support lead", None, "L6", "active"),
        (2, "Ben Ortiz", "ben@firm.test", "Support", "Agent", 1, "L3", "active"),
        (3, "Cara Nguyen", "cara@firm.test", "Sales", "AE", None, "L5", "active"),
        (4, "Dev Patel", "dev@firm.test", "Engineering", "Staff engineer", None, "L7", "active"),
        (5, "Elena Ruiz", "elena@firm.test", "HR", "People partner", None, "L5", "active"),
        (6, "Farid Khan", "farid@firm.test", "Engineering", "Intern", 4, "L1", "active"),
    ],
    "accounts": [
        (101, "Northwind Health", 3, 420000, "negotiation"),
        (102, "Contoso Legal", 3, 180000, "closed-won"),
        (103, "Fabrikam Clinics", 3, 90000, "prospect"),
    ],
    "tickets": [
        (9001, "cio@northwind.test", "SSO login loop after IdP change", "high", "open", 2),
        (9002, "gc@contoso.test", "Need BAA addendum before renewal", "high", "open", 1),
        (9003, "ops@fabrikam.test", "How do I export last quarter's invoices?", "low", "solved", 2),
    ],
    "messages": [
        (1, "#renewals", "cara", "Contoso Legal renews in 21 days. GC asked for the BAA addendum."),
        (2, "#support", "ben", "Northwind SSO loop reproduces only for users in the contractors OU."),
        (3, "#eng", "dev", "IdP group claim is `ngroups`, not `groups`. That is why SSO broke."),
        (4, "#hr", "elena", "Interns do not get salary_band in any export. That is the policy."),
    ],
}


def connect(path: Path | None = None, *, writable: bool = False) -> sqlite3.Connection:
    """Open the hub database. Read-only unless the caller is seeding.

    Tools only read; writes are queued, never applied. Opening with mode=ro means a statement
    that slips past sqlguard still fails at the SQLite layer.
    """
    db = path or DEFAULT_DB
    if writable:
        db.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db))
    else:
        conn = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def seed(path: Path | None = None) -> Path:
    db = path or DEFAULT_DB
    conn = connect(db, writable=True)
    conn.executescript(SCHEMA)
    if conn.execute("SELECT count(*) FROM employees").fetchone()[0] == 0:
        conn.executemany("INSERT INTO employees VALUES (?,?,?,?,?,?,?,?)", SEED["employees"])
        conn.executemany("INSERT INTO accounts VALUES (?,?,?,?,?)", SEED["accounts"])
        conn.executemany("INSERT INTO tickets VALUES (?,?,?,?,?,?)", SEED["tickets"])
        conn.executemany("INSERT INTO messages VALUES (?,?,?,?)", SEED["messages"])
        conn.commit()
    conn.close()
    return db


def rows(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[dict]:
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def main() -> int:
    path = seed()
    print(f"seeded {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
