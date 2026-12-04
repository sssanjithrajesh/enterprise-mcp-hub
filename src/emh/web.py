"""Small review UI so a hiring manager can click the deny/allow matrix.

    EMH_ROLE=intern uv run emh-serve
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from emh.policy import load_policy
from emh.store import connect, seed
from emh.tools import dispatch

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
TOOLS = [
    ("warehouse.ask", "question", "how many employees in Engineering"),
    ("warehouse.sql", "sql", "SELECT name FROM employees"),
    ("hr.lookup", "name", "Farid Khan"),
    ("hr.team", "manager", "Dev Patel"),
    ("hr.compensation", "", ""),
    ("sf.lookup", "name", "Contoso Legal"),
    ("sf.note", "name", "Contoso Legal"),
    ("slack.search", "query", "BAA"),
    ("slack.post", "channel", "#renewals"),
]

# The four clicks a reviewer should try. Each one is a real dispatch, not a canned reply.
SCENARIOS = [
    {
        "title": "Intern asks for salary",
        "why": "Compensation is not on the intern allow-list.",
        "role": "intern",
        "tool": "hr.compensation",
        "value": "",
        "extra": "",
    },
    {
        "title": "Exec asks for salary",
        "why": "The same call, a role that is allowed.",
        "role": "exec",
        "tool": "hr.compensation",
        "value": "",
        "extra": "",
    },
    {
        "title": "Intern asks account stage",
        "why": "The question is allowed. Annual revenue is stripped.",
        "role": "intern",
        "tool": "warehouse.ask",
        "value": "what is the stage of Contoso Legal",
        "extra": "",
    },
    {
        "title": "Analyst tries DROP TABLE",
        "why": "Raw SQL is allowed for this role. A write is still refused.",
        "role": "analyst",
        "tool": "warehouse.sql",
        "value": "DROP TABLE employees",
        "extra": "",
    },
]


def create_app() -> FastAPI:
    seed()
    app = FastAPI(title="Enterprise MCP Hub")

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request, role: str = "intern"):
        policy = load_policy()
        return TEMPLATES.TemplateResponse(
            request,
            "index.html",
            _page(role, policy, result=None, tool="hr.compensation", value="", extra=""),
        )

    @app.post("/call", response_class=HTMLResponse)
    def call(
        request: Request,
        role: str = Form("intern"),
        tool: str = Form(...),
        value: str = Form(""),
        extra: str = Form(""),
    ):
        args: dict = {}
        if tool == "warehouse.ask":
            args["question"] = value
        elif tool == "warehouse.sql":
            args["sql"] = value
        elif tool in ("hr.lookup", "sf.lookup"):
            args["name"] = value
        elif tool == "hr.team":
            args["manager"] = value
        elif tool == "sf.note":
            args["name"] = value
            args["text"] = extra or "Queued from the demo UI"
        elif tool == "slack.search":
            args["query"] = value
        elif tool == "slack.post":
            args["channel"] = value
            args["text"] = extra or "Queued from the demo UI"
        conn = connect()
        try:
            result = dispatch(conn, role, tool, **args)
        finally:
            conn.close()
        policy = load_policy()
        return TEMPLATES.TemplateResponse(
            request,
            "index.html",
            _page(role, policy, result=result, tool=tool, value=value, extra=extra),
        )

    @app.get("/health")
    def health():
        return {"ok": True}

    return app


def _page(role: str, policy: dict, result, tool: str, value: str, extra: str) -> dict:
    return {
        "role": role,
        "roles": list(policy["roles"]),
        "matrix": policy["roles"],
        "tools": TOOLS,
        "scenarios": SCENARIOS,
        "result": result,
        "tool": tool,
        "value": value,
        "extra": extra,
    }


def main() -> None:
    import uvicorn

    os.environ.setdefault("EMH_ROLE", "intern")
    # 0.0.0.0 so a hosted container can receive traffic. PORT is set by the host.
    uvicorn.run(create_app(), host="0.0.0.0", port=int(os.environ.get("PORT", "8010")))


if __name__ == "__main__":
    main()
