"""Local MCP service. No database, application secrets or arbitrary code interface."""

from mcp.server.fastmcp import FastMCP

from app.retrieval import retrieve, select

server = FastMCP("deepwork-evidence")


@server.tool()
def knowledge(query: str) -> list[dict]:
    """Find cited internal notes for a research question."""
    return retrieve(query)


@server.tool()
def metrics(query: str) -> list[dict]:
    """Return annual sample records with prior-year comparisons."""
    result = []
    for r in select(query):
        old, new = float(r["previous"]), float(r["current"])
        result.append(dict(r, growth=round(100 * (new - old) / old, 2) if old else None))
    return result


if __name__ == "__main__":
    server.run(transport="stdio")
