"""Role ? tools. Deny is a structured result, never an exception an agent can ignore."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

CONFIG = Path(__file__).resolve().parents[2] / "config" / "policy.yaml"


@lru_cache
def load_policy(path: Path | None = None) -> dict:
    return yaml.safe_load((path or CONFIG).read_text(encoding="utf-8"))


def allowed(role: str, tool: str, policy: dict | None = None) -> bool:
    doc = policy or load_policy()
    return tool in doc.get("roles", {}).get(role, [])


def hidden_columns(role: str, table: str, policy: dict | None = None) -> set[str]:
    doc = policy or load_policy()
    return set(doc.get("hidden_from", {}).get(role, {}).get(table, []))


def deny(role: str, tool: str) -> dict:
    return {
        "status": "denied",
        "role": role,
        "tool": tool,
        "reason": f"role {role!r} is not on the allow-list for {tool}",
        "file": "config/policy.yaml",
    }
