import os
from pathlib import Path
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(os.getenv("DEEPWORK_HOME", "runtime"))
pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))


def render(s):
    path = ROOT / s["id"]
    path.mkdir(exist_ok=True, parents=True)
    book = Workbook()
    sheet = book.active
    sheet.title = "来源"
    sheet.append(["编号", "标题", "证据", "来源"])
    story = []

    def line(t, size=11, color="#25364b"):
        style = ParagraphStyle(
            "cn",
            fontName="STSong-Light",
            fontSize=size,
            leading=size * 1.55,
            textColor=color,
            wordWrap="CJK",
        )
        story.extend([Paragraph(escape(t), style), Spacer(1, 8)])

    line(
        "DEEPWORK    /    " + ("公开资料摘录" if s["online"] else "模拟数据   ·   仅供演示"),
        12,
        "#087d72",
    )
    line(s["goal"], 21)
    line(s["summary"], 13)
    if s["rows"]:
        sheet.append(["M", "模拟指标", "同比 = (本期 / 上期 - 1) × 100%", "data/metrics.csv"])
        ws = book.create_sheet("模拟数据")
        ws.append(["年份", "公司", "上期", "本期", "单位", "同比 (%)"])
        rows = s["rows"]
        peak = max(float(r["current"]) for r in rows)
        chart = Drawing(425, 30 * len(rows))
        for i, r in enumerate(rows):
            y = chart.height - 22 - i * 30
            chart.add(String(0, y, r["year"] + " " + r["company"], fontName="STSong-Light"))
            chart.add(
                Rect(
                    85,
                    y,
                    220 * float(r["current"]) / peak,
                    11,
                    fillColor="#11867b",
                    strokeColor=None,
                )
            )
            chart.add(
                String(
                    314,
                    y,
                    f"{r['current']}{r['unit']} ({r['growth']}%)",
                    fontName="STSong-Light",
                    fontSize=10,
                )
            )
            ws.append(
                [
                    r["year"],
                    r["company"],
                    float(r["previous"]),
                    float(r["current"]),
                    r["unit"],
                    r["growth"],
                ]
            )
        story.append(chart)
        line("[M] 模拟数据 data/metrics.csv   |   括号内为同比变化。仅比较所选样本。", 10)
    line("证据与来源", 15, "#087d72")
    for c in s["claims"]:
        n = next(n for n in s["notes"] if n["id"] == c["id"])
        line(f"[{n['id']}] {n['title']}", 12)
        line(c["quote"])
        line(n["source"], 9, "#476278")
        sheet.append([n["id"], n["title"], c["quote"], n["source"]])
    for ws in book:
        ws.freeze_panes = "A2"
        for col in ws.columns:
            col[0].font = Font(color="FFFFFF", bold=True)
            col[0].fill = PatternFill("solid", fgColor="10776C")
            ws.column_dimensions[col[0].column_letter].width = min(
                75, max(14, max(len(str(c.value)) for c in col) * 2)
            )
            for cell in col:
                if isinstance(cell.value, str):
                    cell.data_type = "s"
    SimpleDocTemplate(str(path / "temp.pdf"), title=s["goal"]).build(story)
    book.save(path / "temp.xlsx")
    for ext in ("pdf", "xlsx"):
        (path / f"temp.{ext}").replace(path / f"report.{ext}")
