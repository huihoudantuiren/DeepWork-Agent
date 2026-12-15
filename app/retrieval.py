"""Small-corpus hybrid retrieval. No external embedding service required."""

import csv
import json
import re
from pathlib import Path

from rank_bm25 import BM25Plus

DATA = Path(__file__).resolve().parents[1] / "data"
ALIASES = {
    "电动车": "新能源汽车",
    "新能源车": "新能源汽车",
    "云服务": "云计算",
    "咖啡店": "咖啡",
    "BYD": "比亚迪",
    "NIO": "蔚来",
    "XPENG": "小鹏",
}


def rows():
    with (DATA / "metrics.csv").open() as f:
        return list(csv.DictReader(f))


def rewrite(q):
    for old, new in ALIASES.items():
        q = re.sub(old, new, q, flags=re.I)
    return q


def select(q):
    records = rows()
    years = set(re.findall(r"20\d{2}", q))
    names = {r["company"] for r in records if r["company"] in q}
    return [
        r
        for r in records
        if r["year"] in (years or {"2025"})
        and (r["company"] in names if names else r["sector"] in q)
    ]


def grams(s):
    return re.findall(r"(?=([\u4e00-\u9fff]{2}))|([a-z0-9]+)", s.lower())


def retrieve(q, limit=5, expand=False):
    notes = json.loads((DATA / "notes.json").read_text())
    return rank_notes(q, notes, limit, expand)


def rank_notes(q, notes, limit=5, expand=False):
    corpus = [grams(n["title"] + n["text"]) for n in notes]
    query = grams(q)
    if not query:
        return []
    scores = BM25Plus(corpus).get_scores(query)
    overlap = [len(set(query) & set(d)) for d in corpus]
    cosine = [v / (len(set(d)) * len(set(query))) ** 0.5 for d, v in zip(corpus, overlap)]
    ranks = [sorted(range(len(notes)), key=lambda i: -score[i]) for score in (scores, cosine)]
    order = sorted(range(len(notes)), key=lambda i: -sum(1 / (60 + r.index(i) + 1) for r in ranks))
    sectors = {r["sector"] for r in select(q)}
    return [
        dict(notes[i], source="data/notes.json", id=f"N{i + 1}")
        for i in order
        if (expand or overlap[i]) and notes[i]["title"].split(" · ")[0] in sectors
    ][:limit]
