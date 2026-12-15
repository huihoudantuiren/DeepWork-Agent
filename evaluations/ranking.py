"""Compare candidate expansion and GPU reranking on the same labeled queries."""

import asyncio
import json

from app import local
from app.retrieval import retrieve, rewrite
from evaluations.benchmark import probes


async def run():
    totals = {"lexical": 0.0, "expanded": 0.0, "ranked": 0.0}
    positives = 0
    rejected = 0
    for q, gold in probes():
        query = q if retrieve(q) else rewrite(q)
        lexical = retrieve(query)
        docs = retrieve(query, limit=8, expand=True)
        ranked = []
        if docs:
            scores = await local.rank(query, docs)
            ranked = [docs[i] for i in scores["indices"]]
        if not gold:
            rejected += not ranked
            continue
        positives += 1
        for name, items in zip(totals, [lexical, docs, ranked], strict=True):
            totals[name] += len(gold & {n["id"] for n in items[:5]}) / len(gold)
    return {
        "recall@5": {k: round(v / positives, 4) for k, v in totals.items()},
        "positives": positives,
        "correct_rejections": rejected,
    }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), indent=2))
