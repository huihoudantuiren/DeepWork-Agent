"""Bounded research plans and isolated, tool-scoped delegates."""

import asyncio
import hashlib
import json
import re
from graphlib import TopologicalSorter
from urllib.parse import urlsplit

from app import local, report


def decompose(query, online):
    if online:
        return [
            dict(id="discovery", agent="web", query=query, deps=[]),
            dict(
                id="corroboration", agent="web", query=query + " 原始数据 来源", deps=["discovery"]
            ),
            dict(id="merge", agent="audit", query=query, deps=["discovery", "corroboration"]),
        ]
    years = sorted(set(re.findall(r"20\d{2}", query))) or ["2025"]
    if len(years) > 6:
        raise ValueError("year limit")
    plan = [dict(id="notes", agent="research", query=query, deps=[])]
    period = r"20\d{2}\s*年?(?:\s*(?:至|到|和|与|、|,|，|[-–~])\s*20\d{2}\s*年?)*"
    subject = " ".join(re.sub(period, " ", query).split())
    for year in years:
        plan.append(dict(id=year, agent="analyst", query=f"{year} 年 {subject}", deps=[]))
    return [*plan, dict(id="merge", agent="audit", query=query, deps=[x["id"] for x in plan])]


async def schedule(tasks, delegate):
    nodes = {t["id"]: t for t in tasks}
    if len(nodes) != len(tasks) or any(set(t["deps"]) - nodes.keys() for t in tasks):
        raise ValueError("invalid dependencies")
    dag = TopologicalSorter({k: t["deps"] for k, t in nodes.items()})
    dag.prepare()
    results = {}
    while dag.is_active():
        ready = dag.get_ready()
        async with asyncio.TaskGroup() as group:
            pending = {
                k: group.create_task(delegate(nodes[k], {d: results[d] for d in nodes[k]["deps"]}))
                for k in ready
            }
        results.update({k: t.result() for k, t in pending.items()})
        dag.done(*ready)
    return results


class Researcher:
    def __init__(self, call, neural):
        self.call, self.neural = call, neural

    async def run(self, q):
        tool = "candidates" if self.neural else "knowledge"
        notes = await self.call("research", tool, q)
        if not notes or not self.neural:
            return dict(notes=notes, tool=tool)
        scores = await local.rank(q, notes)
        ranked = [
            dict(notes[i], similarity=round(scores["dense"][i], 5), relevance=round(prob, 5))
            for i, prob in zip(scores["indices"], scores["relevance"], strict=True)
        ]
        return dict(notes=ranked, tool="candidates + rank", tokens=scores["tokens"])


class Analyst:
    def __init__(self, call):
        self.call = call

    async def run(self, q):
        tool = "growth" if any(w in q for w in ("增速排名", "增速排行", "增长最快")) else "metrics"
        rows = await self.call("analyst", tool, q)
        for r in rows:
            old = float(r["previous"])
            if old <= 0 or r["growth"] != round(100 * (float(r["current"]) - old) / old, 2):
                raise ValueError("inconsistent growth")
        return dict(rows=rows, tool=tool)


class WebResearcher:
    def __init__(self, search):
        self.search = search

    async def run(self, q, inputs):
        first = inputs.get("discovery", {}).get("notes", [])
        if first:
            host = urlsplit(first[0]["source"]).hostname
            if host:
                q += f" -site:{host}"
        return dict(notes=await self.search(q), tool="search", query=q)


def archive(uid, notes):
    """Keep full search snippets on disk, short verbatim windows in the graph."""
    path = report.ROOT / uid / "evidence"
    path.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(notes, ensure_ascii=False).encode()
    key = hashlib.sha256(raw).hexdigest()
    (path / key).write_bytes(raw)
    return key


def compact(notes, q):
    terms = set(q[i : i + 2] for i in range(len(q) - 1))

    def window(text):
        chunks = [text[i : i + 320] for i in range(0, len(text), 240)]
        return max(chunks, key=lambda c: sum(t in c for t in terms), default="")

    return [dict(n, text=window(n["text"]), id=f"W{i}") for i, n in enumerate(notes[:8], 1)]


def corroborate(claims, notes):
    """Match each extract verbatim on a second host, retaining both citations."""
    pairs = {}
    for c in claims:
        matches = {}
        for n in notes:
            url = urlsplit(n["source"])
            host = (url.hostname or "").lower().removeprefix("www.").rstrip(".")
            if host and url.scheme in ("http", "https") and c["quote"] in n["text"]:
                matches.setdefault(host, n["id"])
        if len(matches) < 2:
            return []
        for uid in [c["id"], *matches.values()]:
            pairs[uid, c["quote"]] = dict(id=uid, quote=c["quote"])
    return list(pairs.values())


async def run_plan(s, call, search):
    research = Researcher(call, s.get("neural"))
    analyst = Analyst(call)
    web = WebResearcher(search)
    tasks = (
        s["plan"]
        if s.get("plan") and isinstance(s["plan"][0], dict)
        else decompose(s["query"], s["online"])
    )

    async def delegate(t, inputs):
        agent = t["agent"]
        if agent == "research":
            return await research.run(t["query"])
        if agent == "analyst":
            return await analyst.run(t["query"])
        if agent == "web":
            return await web.run(t["query"], inputs)
        notes = {}
        rows = []
        for v in inputs.values():
            for n in v.get("notes", []):
                notes.setdefault(n["source"] if s["online"] else n["id"], n)
            rows.extend(v.get("rows", []))
        if not s["online"] and any("rows" in v and not v["rows"] for v in inputs.values()):
            rows = []
        return dict(notes=list(notes.values()), rows=rows, tool="merge")

    outputs = await schedule(tasks, delegate)
    merged = outputs["merge"]
    if s["online"]:
        merged["archive"] = archive(s["id"], merged["notes"])
        merged["notes"] = compact(merged["notes"], s["query"])
    trace = [
        dict(
            t,
            query=outputs[t["id"]].get("query", t["query"]),
            tool=outputs[t["id"]]["tool"],
            round=s["retry"] + 1,
        )
        for t in tasks
    ]
    return dict(
        notes=merged["notes"],
        rows=merged["rows"],
        archive=merged.get("archive"),
        tokens=s["tokens"] + sum(v.get("tokens", 0) for v in outputs.values()),
        trace=s.get("trace", []) + trace,
    )
