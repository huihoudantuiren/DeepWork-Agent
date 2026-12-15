"""Reproducible single-relevant-document ranking comparison."""

import argparse
import asyncio
import hashlib
import json
from pathlib import Path
from statistics import mean

from app import local
from app.retrieval import rank_notes

ROOT = Path(__file__).parent
DATA = ROOT / "fixtures/ranking.json"
REFERENCE = ROOT / "baseline.json"


def metrics(ranks):
    return {
        "hit@1": round(mean(r == 1 for r in ranks), 4),
        "mrr@5": round(mean(1 / r if r else 0 for r in ranks), 4),
        "recall@5": round(mean(bool(r) for r in ranks), 4),
    }


def position(items, expected):
    return next((i for i, d in enumerate(items[:5], 1) if d["id"] == expected), 0)


async def evaluate(gpu=False):
    fixture = json.loads(DATA.read_text())
    docs = [dict(title=f"{sector} · {name}", text=text) for sector, name, text, *_ in fixture]
    rows = []
    model = await local.available() if gpu else None
    if gpu and not model:
        raise RuntimeError("Start the Qwen worker and set DEEPWORK_LOCAL=1")
    for i, (_, _, _, direct, paraphrase) in enumerate(fixture, 1):
        for style, query in (("direct", direct), ("paraphrase", paraphrase)):
            gold = f"N{i}"
            hits = rank_notes(query, docs)
            pool = rank_notes(query, docs, limit=8, expand=True)
            ranks = {"lexical": position(hits, gold), "expanded": position(pool, gold)}
            if gpu:
                score = await local.rank(query, pool)
                order = sorted(range(len(pool)), key=lambda j: -score["dense"][j])
                fused = sorted(order, key=lambda j: -(1 / (60 + j) + 1 / (60 + order.index(j))))
                ranks["fused"] = position([pool[j] for j in fused], gold)
                ranks["reranked"] = position([pool[j] for j in score["indices"]], gold)
            rows.append(dict(gold=gold, style=style, ranks=ranks))
    summary = {}
    for group in ("all", "direct", "paraphrase"):
        subset = [r for r in rows if group == "all" or group == r["style"]]
        summary[group] = {k: metrics([r["ranks"][k] for r in subset]) for k in rows[0]["ranks"]}
    return dict(
        fixture_sha256=hashlib.sha256(DATA.read_bytes()).hexdigest(),
        model=model,
        summary=summary,
        cases=rows,
    )


def compare(current, reference):
    if current["fixture_sha256"] != reference["fixture_sha256"]:
        raise ValueError("Ranking fixture changed; do not compare incompatible results")
    return {
        group: {
            method: {
                key: round(value - reference["summary"][group][method][key], 4)
                for key, value in scores.items()
            }
            for method, scores in methods.items()
        }
        for group, methods in current["summary"].items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true", help="Include GPU fusion and reranking")
    parser.add_argument("--output", type=Path, help="Write per-query ranks to a new JSON file")
    args = parser.parse_args()
    result = asyncio.run(evaluate(args.local))
    if args.output:
        with args.output.open("x") as f:
            json.dump(result, f, indent=2)
            f.write("\n")
    print(json.dumps(result["summary"], indent=2))
    if REFERENCE.exists():
        print("Change from reference")
        print(json.dumps(compare(result, json.loads(REFERENCE.read_text())), indent=2))
