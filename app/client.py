import asyncio
import sys
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@asynccontextmanager
async def connect():
    params = StdioServerParameters(command=sys.executable, args=["-m", "app.tools"])
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        schemas = {t.name: t.inputSchema for t in (await session.list_tools()).tools}

        async def call(role, name, q):
            if {"research": "knowledge", "analyst": "metrics"}.get(
                role
            ) != name or name not in schemas:
                raise PermissionError(name)
            for attempt in range(2):
                try:
                    async with asyncio.timeout(10):
                        res = await session.call_tool(name, {"query": q})
                    if res.isError:
                        raise RuntimeError(name)
                    return res.structuredContent["result"]
                except (TimeoutError, RuntimeError):
                    if attempt:
                        raise

        yield call, schemas
