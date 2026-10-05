"""English ? SQL for a closed warehouse. A grammar, not a model.

Databricks lists Text2SQL as an FDE deliverable. Most portfolios call an LLM and
hope. That is how DROP sneaks in. This module only emits statements we wrote,
with bound parameters. Anything it cannot parse is a refusal.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from emh.sqlguard import UnsafeSQL, guard


@dataclass(frozen=True)
class Plan:
    sql: str
    params: tuple
    source: str


def _dept(name: str) -> str:
    return name.strip().strip("?").title()


PATTERNS: list[tuple[re.Pattern[str], str, str]] = [
    (
        re.compile(r"^how many employees(?: are there)?(?: in (?P<dept>[\w &]+))?$", re.I),
        "count_employees",
        "department",
    ),
    (
        re.compile(r"^list(?: all)? employees in (?P<dept>[\w &]+)$", re.I),
        "list_employees",
        "department",
    ),
    (
        re.compile(r"^who manages (?P<name>[\w .]+)\??$", re.I),
        "who_manages",
        "name",
    ),
    (
        re.compile(r"^what(?: is|'s) the stage of (?P<acct>[\w .]+)\??$", re.I),
        "account_stage",
        "account",
    ),
    (
        re.compile(r"^how many open tickets$", re.I),
        "open_tickets",
        "",
    ),
    (
        re.compile(r"^open tickets for (?P<acct>[\w .]+)$", re.I),
        "tickets_for",
        "account",
    ),
    (
        re.compile(r"^what did (?P<author>[\w .]+) say in slack$", re.I),
        "slack_by",
        "author",
    ),
    (
        re.compile(r"^messages in (?P<channel>#[\w-]+)$", re.I),
        "slack_channel",
        "channel",
    ),
]


def compile_question(question: str) -> Plan:
    q = " ".join(question.strip().split())
    for pattern, name, _kind in PATTERNS:
        m = pattern.match(q)
        if not m:
            continue
        gd = m.groupdict()
        if name == "count_employees":
            dept = gd.get("dept")
            if dept:
                return Plan(
                    "SELECT count(*) AS n FROM employees WHERE department = ?",
                    (_dept(dept),),
                    name,
                )
            return Plan("SELECT count(*) AS n FROM employees", (), name)
        if name == "list_employees":
            return Plan(
                "SELECT id, name, title, department, status FROM employees WHERE department = ? ORDER BY name",
                (_dept(gd["dept"]),),
                name,
            )
        if name == "who_manages":
            return Plan(
                "SELECT m.name AS manager, m.title FROM employees e "
                "LEFT JOIN employees m ON e.manager_id = m.id WHERE e.name = ?",
                (gd["name"].strip().title(),),
                name,
            )
        if name == "account_stage":
            return Plan(
                "SELECT name, stage, arr FROM accounts WHERE name = ?",
                (gd["acct"].strip().title(),),
                name,
            )
        if name == "open_tickets":
            return Plan("SELECT count(*) AS n FROM tickets WHERE status = 'open'", (), name)
        if name == "tickets_for":
            return Plan(
                "SELECT id, requester, subject, priority, status FROM tickets "
                "WHERE requester LIKE ? OR subject LIKE ?",
                (f"%{gd['acct'].strip()}%", f"%{gd['acct'].strip()}%"),
                name,
            )
        if name == "slack_by":
            return Plan(
                "SELECT channel, author, text FROM messages WHERE author = ?",
                (gd["author"].strip().lower(),),
                name,
            )
        if name == "slack_channel":
            return Plan(
                "SELECT author, text FROM messages WHERE channel = ?",
                (gd["channel"].strip().lower(),),
                name,
            )
    raise UnsafeSQL(
        "question is outside the grammar; refuse rather than guess. "
        "See evals/cases.yaml for the questions this warehouse answers."
    )


def compile_and_guard(question: str) -> Plan:
    plan = compile_question(question)
    guard(plan.sql)
    return plan
