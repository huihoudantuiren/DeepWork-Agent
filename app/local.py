"""Only contact the operator-enabled loopback worker, never a user-supplied URL."""

import os

import httpx


async def available():
    if os.getenv("DEEPWORK_LOCAL") != "1":
        return None
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=2) as client:
            r = await client.get("http://127.0.0.1:18732/health")
            r.raise_for_status()
            return r.json()["model"]
    except (httpx.HTTPError, ValueError, KeyError):
        return None


async def infer(task, choices=None):
    if os.getenv("DEEPWORK_LOCAL") != "1":
        raise RuntimeError("Local inference disabled")
    async with httpx.AsyncClient(trust_env=False, timeout=45) as client:
        r = await client.post(
            "http://127.0.0.1:18732/infer", json={"task": task, "choices": choices or []}
        )
        r.raise_for_status()
        return r.json()


async def rank(query, notes):
    if os.getenv("DEEPWORK_LOCAL") != "1":
        raise RuntimeError("Local inference disabled")
    async with httpx.AsyncClient(trust_env=False, timeout=45) as client:
        r = await client.post(
            "http://127.0.0.1:18732/rank",
            json={"query": query, "documents": [n["title"] + " " + n["text"] for n in notes]},
        )
        r.raise_for_status()
        return r.json()
