import sqlite3
from pathlib import Path

import pytest

from emh.sqlguard import UnsafeSQL, guard
from emh.store import connect, seed
from emh.tools import dispatch


def test_guard_blocks_writes():
    for sql in ("DROP TABLE employees", "delete from employees", "SELECT 1; DROP TABLE t"):
        try:
            guard(sql)
        except UnsafeSQL:
            continue
        raise AssertionError(sql)


def test_connection_refuses_writes_that_bypass_the_guard(tmp_path: Path):
    db = tmp_path / "h.db"
    seed(db)
    conn = connect(db)
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        conn.execute("DELETE FROM employees")
    assert conn.execute("SELECT count(*) FROM employees").fetchone()[0] == 6
    conn.close()


def test_intern_denied_compensation_and_sql(tmp_path: Path):
    db = tmp_path / "h.db"
    seed(db)
    conn = connect(db)
    assert dispatch(conn, "intern", "hr.compensation")["status"] == "denied"
    assert dispatch(conn, "intern", "warehouse.sql", sql="SELECT 1")["status"] == "denied"
    conn.close()


def test_intern_ask_hides_arr(tmp_path: Path):
    db = tmp_path / "h.db"
    seed(db)
    conn = connect(db)
    out = dispatch(conn, "intern", "warehouse.ask", question="what is the stage of Contoso Legal")
    assert out["status"] == "ok"
    assert out["records"][0]["stage"] == "closed-won"
    assert "arr" not in out["records"][0]
    conn.close()


def test_exec_sees_bands_and_note_queues(tmp_path: Path):
    db = tmp_path / "h.db"
    seed(db)
    conn = connect(db)
    bands = dispatch(conn, "exec", "hr.compensation")
    assert bands["status"] == "ok" and any(r["salary_band"] == "L7" for r in bands["records"])
    note = dispatch(conn, "sales", "sf.note", name="Contoso Legal", text="renewal")
    assert note["status"] == "ok" and note["queued"] is True
    conn.close()
