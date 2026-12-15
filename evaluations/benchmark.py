"""100 deterministic retrieval probes with reference labels independent of the retriever."""

import json

from app.retrieval import retrieve, rewrite


def probes():
    cases = []
    for subjects, expected in [
        (["比亚迪", "小鹏", "蔚来", "电动车", "新能源汽车"], {"N1", "N2"}),
        (["云计算", "云服务", "星河", "云帆", "远山"], {"N3", "N4"}),
        (["松林", "南风", "晨露", "咖啡店", "咖啡"], {"N5", "N6"}),
    ]:
        for topic in subjects:
            for year in (2024, 2025):
                for intent in ("规模", "竞争情况", "同比增长"):
                    cases.append((f"{year} 年{topic}{intent}", expected))
    cases += [
        (s, set())
        for s in [
            "半导体",
            "消费电子",
            "旅游",
            "芯片价格",
            "手机出货量",
            "保险业",
            "医疗器械",
            "航空运输",
            "疫苗市场",
            "银行业",
        ]
    ]

    return cases


def run():
    cases = probes()

    def score(retry):
        recall = []
        rejected = 0
        for q, gold in cases:
            hits = retrieve(q)
            if retry and not hits:
                hits = retrieve(rewrite(q))
            if gold:
                recall.append(len(gold & {d["id"] for d in hits}) / len(gold))
            else:
                rejected += int(not hits)
        return {"recall@5": round(sum(recall) / len(recall), 4), "correct_rejections": rejected}

    return {"positive": 90, "negative": 10, "one_pass": score(False), "with_rewrite": score(True)}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
