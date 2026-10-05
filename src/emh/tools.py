"""The tool implementations. Each one is boring on purpose: lookup, search, queue a write."""

from __future__ import annotations

import sqlite3

from emh.policy import allowed, deny, hidden_columns
from emh.sqlguard import UnsafeSQL, guard
from emh.store import rows
from emh.text2sql import compile_and_guard


def _strip(role: str, table: str, records: list[dict]) -> list[dict]:
    hide = hidden_columns(role, table)
    if not hide:
        return records
    return [{k: v for k, v in r.items() if k not in hide} for r in records]


def dispatch(conn: sqlite3.Connection, role: str, tool: str, **args) -> dict:
    if not allowed(role, tool):
        return deny(role, tool)
    try:
        return {"status": "ok", "tool": tool, **_run(conn, role, tool, args)}
    except UnsafeSQL as exc:
        return {"status": "refused", "tool": tool, "reason": str(exc)}
    except Exception as exc:  # noqa: BLE001 — MCP must not crash the agent
        return {"status": "error", "tool": tool, "reason": str(exc)}


def _run(conn: sqlite3.Connection, role: str, tool: str, args: dict) -> dict:
    if tool == "hr.lookup":
        name = args.get("name") or args.get("email") or ""
        found = rows(
            conn,
            "SELECT * FROM employees WHERE name = ? OR personal_email = ?",
            (name, name),
        )
        return {"records": _strip(role, "employees", found)}
    if tool == "hr.team":
        manager = args.get("manager") or ""
        found = rows(
            conn,
            "SELECT e.* FROM employees e JOIN employees m ON e.manager_id = m.id "
            "WHERE m.name = ? OR m.personal_email = ?",
            (manager, manager),
        )
        return {"records": _strip(role, "employees", found)}
    if tool == "hr.compensation":
        found = rows(conn, "SELECT name, department, title, salary_band FROM employees ORDER BY name")
        return {"records": found}
    if tool == "sf.lookup":
        name = args.get("name") or ""
        found = rows(conn, "SELECT * FROM accounts WHERE name = ?", (name,))
        return {"records": _strip(role, "accounts", found)}
    if tool == "sf.note":
        # Writes are recorded locally so the demo is complete without a Salesforce token.
        # A production adapter would enqueue this the way CCR does.
        return {
            "queued": True,
            "account": args.get("name"),
            "note": args.get("text"),
            "idempotency_key": f"sf:note:{args.get('name')}:{hash(args.get('text'))}",
        }
    if tool == "slack.search":
        q = f"%{args.get('query', '')}%"
        found = rows(
            conn,
            "SELECT channel, author, text FROM messages WHERE text LIKE ? OR channel LIKE ?",
            (q, q),
        )
        return {"records": found}
    if tool == "slack.post":
        return {
            "queued": True,
            "channel": args.get("channel"),
            "text": args.get("text"),
            "idempotency_key": f"slack:post:{args.get('channel')}:{hash(args.get('text'))}",
        }
    if tool == "warehouse.ask":
        plan = compile_and_guard(args.get("question") or "")
        result = rows(conn, plan.sql, plan.params)
        if "employees" in plan.sql.lower():
            result = _strip(role, "employees", result)
        if "accounts" in plan.sql.lower():
            result = _strip(role, "accounts", result)
        return {"sql": plan.sql, "params": list(plan.params), "grammar": plan.source, "records": result}
    if tool == "warehouse.sql":
        sql = guard(args.get("sql") or "")
        result = rows(conn, sql)
        return {"sql": sql, "records": result}
    raise KeyError(tool)
