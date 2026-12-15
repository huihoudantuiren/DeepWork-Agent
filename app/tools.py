"""Read-only MCP providers with separate tool inventories."""

import sys

from mcp.server.fastmcp import FastMCP

from app.retrieval import retrieve, select


def knowledge(query: str) -> list[dict]:
    """Find lexically matched internal notes."""
    return retrieve(query)


def candidates(query: str) -> list[dict]:
    """Include sector notes with no literal overlap for neural scoring."""
    return retrieve(query, limit=8, expand=True)


def metrics(query: str) -> list[dict]:
    """Return annual sample records with prior-year comparisons."""
    result = []
    for r in select(query):
        old, new = float(r["previous"]), float(r["current"])
        result.append(dict(r, growth=round(100 * (new - old) / old, 2) if old else None))
    return result


def growth(query: str) -> list[dict]:
    """Rank annual samples by year-over-year growth."""
    return sorted(metrics(query), key=lambda r: r["growth"], reverse=True)


if __name__ == "__main__":
    role = sys.argv[1]
    server = FastMCP("deepwork-" + role)
    for fn in {"research": [knowledge, candidates], "analyst": [metrics, growth]}[role]:
        server.tool()(fn)
    server.run(transport="stdio")
