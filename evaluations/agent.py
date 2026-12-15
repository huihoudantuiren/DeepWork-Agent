"""Exercise the HTTP API, graph, tool processes and artifacts in temporary storage."""

import argparse
import json
import os
import tempfile
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pypdf import PdfReader

CASES = [
    ("2025 年新能源汽车销量", "done", 3, "比亚迪", 0),
    ("2024 到 2025 云计算收入增长", "done", 6, "云帆", 0),
    ("咖啡增长最快", "done", 3, "南风", 0),
    ("电动车增长", "done", 3, "小鹏", 1),
    ("半导体行业", "insufficient", 0, "", 1),
    ("2010 咖啡", "insufficient", 0, "", 1),
    ("云计算和咖啡对比", "insufficient", 6, "", 1),
]


def evaluate(api, local):
    results = []
    for goal, status, count, expected, retry in CASES:
        response = api.post("/api/jobs", json={"goal": goal, "local": local})
        response.raise_for_status()
        path = "/api/jobs/" + response.json()["id"]
        api.get(path + "/events").raise_for_status()
        job = api.get(path).json()
        s = job["state"]
        pdf = api.get(path + "/files/pdf")
        book = api.get(path + "/files/xlsx")
        checks = {
            "status": job["status"] == status,
            "rows": len(s.get("rows", [])) == count,
            "summary": expected in s.get("summary", ""),
            "retries": s.get("retry") == retry,
        }
        if status == "done":
            sources = {n["id"]: n["text"] for n in s.get("notes", [])}
            checks["quotes"] = bool(s.get("claims")) and all(
                c["quote"] in sources.get(c["id"], "") for c in s.get("claims", [])
            )
            checks["pdf"] = pdf.is_success and bool(PdfReader(BytesIO(pdf.content)).pages)
            checks["xlsx"] = (
                book.is_success
                and load_workbook(BytesIO(book.content))["模拟数据"].max_row == count + 1
            )
            if local:
                checks["rank"] = "relevance" in s.get("notes", [{}])[0] if s.get("notes") else False
        else:
            checks["blocked"] = pdf.status_code == book.status_code == 409
        results.append(dict(goal=goal, failed=[k for k, v in checks.items() if not v]))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["DEEPWORK_HOME"] = str(Path(tmp))
        from app.main import app

        with TestClient(app) as client:
            results = evaluate(client, args.local)
        passed = sum(not row["failed"] for row in results)
        print(
            json.dumps(
                dict(passed=passed, total=len(results), cases=results), ensure_ascii=False, indent=2
            )
        )
        raise SystemExit(int(passed != len(results)))
