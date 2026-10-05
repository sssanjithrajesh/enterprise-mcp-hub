"""Warehouse writes never go through this process. SELECT / WITH only, one statement."""

from __future__ import annotations

import re

_COMMENT = re.compile(r"--.*?$|/\*.*?\*/", re.S | re.M)
_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|attach|detach|pragma|replace|create|grant|revoke|vacuum)\b",
    re.I,
)


class UnsafeSQL(ValueError):
    pass


def guard(sql: str) -> str:
    if not sql or not sql.strip():
        raise UnsafeSQL("empty SQL")
    cleaned = _COMMENT.sub("", sql).strip()
    if ";" in cleaned.rstrip(";"):
        raise UnsafeSQL("one statement only")
    cleaned = cleaned.rstrip(";").strip()
    head = cleaned.split(None, 1)[0].lower() if cleaned else ""
    if head not in {"select", "with"}:
        raise UnsafeSQL(f"only SELECT/WITH is allowed, got {head!r}")
    if _FORBIDDEN.search(cleaned):
        raise UnsafeSQL("statement contains a forbidden keyword")
    return cleaned
