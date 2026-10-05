"""One MCP server, four systems, deny-by-default.

    EMH_ROLE=analyst uv run emh-mcp
"""

from __future__ import annotations

import os

from mcp.server.mcpserver import MCPServer

from emh.store import connect, seed
from emh.tools import dispatch


def build(role: str | None = None) -> MCPServer:
    server = MCPServer(
        "enterprise-mcp-hub",
        instructions=(
            "Salesforce (accounts), Slack (messages), HR (employees), and a warehouse. "
            "Writes are queued. Text2SQL only answers questions in the grammar. "
            "If a tool returns status=denied, explain that to the user; do not retry as another role."
        ),
    )
    seed()

    def current_role() -> str:
        return role or os.environ.get("EMH_ROLE", "intern")

    def call(tool: str, **args) -> dict:
        conn = connect()
        try:
            return dispatch(conn, current_role(), tool, **args)
        finally:
            conn.close()

    @server.tool(description="Look up one employee by name or email. Salary is stripped unless the role allows it.")
    def hr_lookup(name: str) -> dict:
        return call("hr.lookup", name=name)

    @server.tool(description="List people who report to this manager.")
    def hr_team(manager: str) -> dict:
        return call("hr.team", manager=manager)

    @server.tool(description="Salary bands. Exec only.")
    def hr_compensation() -> dict:
        return call("hr.compensation")

    @server.tool(description="Look up a Salesforce account by exact name.")
    def sf_lookup(name: str) -> dict:
        return call("sf.lookup", name=name)

    @server.tool(description="Queue a note on an account. Idempotent.")
    def sf_note(name: str, text: str) -> dict:
        return call("sf.note", name=name, text=text)

    @server.tool(description="Search Slack-like messages.")
    def slack_search(query: str) -> dict:
        return call("slack.search", query=query)

    @server.tool(description="Queue a Slack message. Idempotent.")
    def slack_post(channel: str, text: str) -> dict:
        return call("slack.post", channel=channel, text=text)

    @server.tool(description="Ask a warehouse question in English. Refuses anything outside the grammar. SELECT only.")
    def warehouse_ask(question: str) -> dict:
        return call("warehouse.ask", question=question)

    @server.tool(description="Run a SELECT. DROP/DELETE/INSERT/UPDATE are refused. Analyst+ only.")
    def warehouse_sql(sql: str) -> dict:
        return call("warehouse.sql", sql=sql)

    return server


def main() -> None:
    build().run()


if __name__ == "__main__":
    main()
