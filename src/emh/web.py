"""Small review UI so a hiring manager can click the deny/allow matrix.

    EMH_ROLE=intern uv run emh-serve
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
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


def create_app() -> FastAPI:
    seed()
    app = FastAPI(title="Enterprise MCP Hub")

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request, role: str = "intern"):
        policy = load_policy()
        roles = list(policy["roles"])
        return TEMPLATES.TemplateResponse(
            request,
            "index.html",
            {"role": role, "roles": roles, "matrix": policy["roles"], "tools": TOOLS, "result": None},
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
            {
                "role": role,
                "roles": list(policy["roles"]),
                "matrix": policy["roles"],
                "tools": TOOLS,
                "result": result,
            },
        )

    @app.get("/health")
    def health():
        return {"ok": True}

    return app


def main() -> None:
    import uvicorn

    os.environ.setdefault("EMH_ROLE", "intern")
    uvicorn.run(create_app(), host="127.0.0.1", port=int(os.environ.get("PORT", "8010")))


if __name__ == "__main__":
    main()
