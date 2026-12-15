"""Discover capabilities on separate, least-privilege stdio servers."""

import asyncio
import os
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

POLICY = {"research": ("knowledge", "candidates"), "analyst": ("metrics", "growth")}


def command(role):
    args = [sys.executable, "-B", "-m", "app.tools", role]
    if os.getenv("DEEPWORK_SANDBOX") != "1":
        return args
    # Do not mount the repository root, user home, runtime, or credentials.
    root = Path.cwd()
    cmd = [
        "bwrap",
        "--die-with-parent",
        "--unshare-all",
        "--new-session",
        "--clearenv",
        "--setenv",
        "HOME",
        "/tmp",
        "--setenv",
        "OPENBLAS_NUM_THREADS",
        "1",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
    ]
    for mount in dict.fromkeys(
        [
            "/usr",
            "/lib",
            "/lib64",
            sys.base_prefix,
            sys.prefix,
            str(root / "app"),
            str(root / "data"),
        ]
    ):
        if Path(mount).exists():
            cmd += ["--ro-bind", mount, mount]
    return [*cmd, "--chdir", str(root), "--", *args]


@asynccontextmanager
async def connect():
    async with AsyncExitStack() as stack:
        sessions, schemas = {}, {}
        for role, allowed in POLICY.items():
            executable, *args = command(role)
            params = StdioServerParameters(command=executable, args=args)
            streams = await stack.enter_async_context(stdio_client(params))
            session = await stack.enter_async_context(ClientSession(*streams))
            await session.initialize()
            for tool in (await session.list_tools()).tools:
                if tool.name in allowed:
                    schemas[tool.name] = tool.inputSchema
                    sessions[role, tool.name] = session

        async def call(role, name, q):
            if (role, name) not in sessions:
                raise PermissionError(name)
            for attempt in range(2):
                try:
                    async with asyncio.timeout(10):
                        res = await sessions[role, name].call_tool(name, {"query": q})
                    if res.isError:
                        raise RuntimeError(name)
                    return res.structuredContent["result"]
                except (TimeoutError, RuntimeError):
                    if attempt:
                        raise

        yield call, schemas
