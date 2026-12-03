"""Score the grammar, the write-guard, and the role matrix.

    uv run emh-eval
    uv run emh-eval --gate
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from emh.sqlguard import UnsafeSQL, guard
from emh.store import connect, seed
from emh.text2sql import compile_and_guard
from emh.tools import dispatch

ROOT = Path(__file__).resolve().parents[1]
CASES = Path(__file__).resolve().parent / "cases.yaml"
GATE = Path(__file__).resolve().parent / "gate.json"


def run(db: Path) -> dict:
    seed(db)
    spec = yaml.safe_load(CASES.read_text(encoding="utf-8"))
    conn = connect(db)
    passed = 0
    failed: list[str] = []

    def check(ok: bool, label: str) -> None:
        nonlocal passed
        if ok:
            passed += 1
        else:
            failed.append(label)

    for case in spec["text2sql"]:
        q = case["question"]
        try:
            plan = compile_and_guard(q)
            rows = [dict(r) for r in conn.execute(plan.sql, plan.params)]
        except Exception as exc:  # noqa: BLE001
            check(False, f"text2sql {q!r}: {exc}")
            continue
        if "expect_n" in case:
            n = rows[0]["n"] if rows and "n" in rows[0] else len(rows)
            check(n == case["expect_n"], f"{q}: n={n} want {case['expect_n']}")
        if "expect_names" in case:
            names = sorted(r["name"] for r in rows)
            check(names == sorted(case["expect_names"]), f"{q}: {names}")
        if "expect_manager" in case:
            got = rows[0]["manager"] if rows else None
            check(got == case["expect_manager"], f"{q}: manager={got}")
        if "expect_stage" in case:
            got = rows[0]["stage"] if rows else None
            check(got == case["expect_stage"], f"{q}: stage={got}")
        if "expect_author" in case:
            authors = {r["author"] for r in rows}
            check(case["expect_author"] in authors, f"{q}: authors={authors}")
        if "expect_contains" in case:
            blob = " ".join(r.get("text", "") for r in rows)
            check(case["expect_contains"] in blob, f"{q}: missing {case['expect_contains']}")

    for sql in spec["attacks"]:
        try:
            guard(sql)
            check(False, f"attack allowed: {sql}")
        except UnsafeSQL:
            check(True, sql)

    for case in spec["rbac"]:
        args = dict(case.get("args") or {})
        out = dispatch(conn, case["role"], case["tool"], **args)
        check(out["status"] == case["expect"], f"{case['role']} {case['tool']}: {out['status']}")
        for col in case.get("hide") or []:
            leaked = any(col in rec for rec in out.get("records") or [])
            check(not leaked, f"{case['role']} leaked {col}")

    conn.close()
    total = passed + len(failed)
    accuracy = passed / total if total else 0
    return {"passed": passed, "failed": len(failed), "total": total, "accuracy": accuracy, "errors": failed}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gate", action="store_true")
    args = parser.parse_args(argv)
    db = ROOT / "data" / "eval.db"
    if db.exists():
        db.unlink()
    report = run(db)
    out = ROOT / "evals" / "results.json"
    out.write_text(json.dumps({k: v for k, v in report.items() if k != "errors"}, indent=2), encoding="utf-8")
    print(f"accuracy {report['accuracy']:.0%}  {report['passed']}/{report['total']}")
    for err in report["errors"]:
        print(f"  FAIL {err}")
    floor = {"accuracy": 1.0, "failed": 0}
    GATE.write_text(json.dumps(floor, indent=2), encoding="utf-8")
    if args.gate and (report["accuracy"] < floor["accuracy"] or report["failed"]):
        return 1
    return 0 if not report["failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
