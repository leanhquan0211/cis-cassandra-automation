"""Four-state reports. Technical results and human review remain distinguishable."""

from collections import Counter
from html import escape
import json
from pathlib import Path
from cis_lab.model import STATUSES
from cis_lab.validation import validate_results
from cis_lab.redaction import redact

COLORS = {
    "PASS": "#166534",
    "FAIL": "#b91c1c",
    "NEEDS_REVIEW": "#854d0e",
    "ERROR": "#7e22ce",
}
LABELS = {
    "PASS": "Đạt",
    "FAIL": "Không đạt",
    "NEEDS_REVIEW": "Cần rà soát",
    "ERROR": "Lỗi kiểm tra",
}


# Tạo dòng tổng kết số lượng trạng thái.
def summary_text(summary):
    totals = " | ".join(f"{s}={summary['status_counts'][s]}" for s in STATUSES)
    return f"{summary['represented_control_count']} tiêu chí / {summary['result_count']} bản ghi. {totals}"


# Đếm kết quả theo trạng thái, module và phạm vi.
def summarize_results(rows):
    rows = validate_results(rows)
    if any(r["schema_version"] != "2.0" for r in rows):
        raise ValueError(
            "Current HTML/PDF reports require schema 2.0. Use saved historical reports or terminal view for v1."
        )
    counts = Counter(r["status"] for r in rows)
    return {
        "result_count": len(rows),
        "represented_control_count": len({r["control_id"] for r in rows}),
        "status_counts": {status: counts[status] for status in STATUSES},
        "manual_pending": sum(
            r["cis_status"] == "M" and r["status"] == "NEEDS_REVIEW" for r in rows
        ),
        "note": "PASS/FAIL là kết luận trong phạm vi run. M cần xác nhận của người rà soát.",
    }


# Xuất báo cáo HTML có màu từ dữ liệu đã xác thực.
def generate_html_report(rows, path):
    rows = redact(validate_results(rows))
    summary = summarize_results(rows)
    if any(("FIXTURE" in r["evidence"] for r in rows)):
        fixture_note = "<p><b>DỮ LIỆU KIỂM THỬ: không phải kết quả từ máy thật.</b></p>"
    else:
        fixture_note = ""
    body = []
    for r in rows:
        body.append(
            "<tr>"
            + "".join(
                "<td>" + escape(str(r[k])) + "</td>"
                for k in ("control_id", "cis_status", "owner", "scope", "target")
            )
            + f'<td style="color:{COLORS[r["status"]]}"><b>{r["status"]}</b></td>'
            + "<td>"
            + escape(r["technical_status"])
            + "</td><td>"
            + escape(r["reason"])
            + "</td></tr>"
        )
    legend = " | ".join(
        f'<span style="color:{COLORS[s]}">{s} — {LABELS[s]}</span>' for s in STATUSES
    )
    details = "".join(
        "<details><summary>"
        + escape(r["control_id"] + " / " + r["target"])
        + "</summary><pre>"
        + escape(
            json.dumps(
                {
                    "actual": r["actual"],
                    "expected": r["expected"],
                    "evidence": r["evidence"],
                    "review_state": r["review_state"],
                    "manual_review": r.get("manual_review"),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        + "</pre></details>"
        for r in rows
    )
    document = f"""<!doctype html><html lang="vi"><meta charset="utf-8"><title>Kết quả CIS Cassandra</title>
<style>body{{font:15px Arial,sans-serif;margin:24px}}table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #ddd;padding:8px;text-align:left}}pre{{white-space:pre-wrap;overflow-wrap:anywhere}}</style>
<h1>Kết quả đánh giá CIS Cassandra</h1><p>CIS Apache Cassandra 4.0 Benchmark v1.3.0</p>{fixture_note}<p>{legend}</p><p>{escape(summary_text(summary))}</p>
<p>Kết quả kỹ thuật và xác nhận Manual được trình bày riêng. Báo cáo chỉ phản ánh bằng chứng của lượt chạy.</p>
<table><thead><tr><th>CIS</th><th>A/M</th><th>TV</th><th>Scope</th><th>Đối tượng</th><th>Kết luận</th><th>Kỹ thuật</th><th>Lý do</th></tr></thead>
<tbody>{"".join(body)}</tbody></table>{details}</html>"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(document, encoding="utf-8")


# Xuất PDF cùng kết quả, giữ phân biệt kỹ thuật và Manual.
def generate_pdf_report(rows, path, source_path=None):
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
    )

    rows = redact(validate_results(rows))
    candidates = [
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
    ]
    font = next((p for p in candidates if p.is_file()), None)
    if font is None:
        raise ValueError("A Unicode font is required for Vietnamese PDF")
    name = "CISUnicode"
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name, str(font)))
    style = ParagraphStyle("CISBody", fontName=name, fontSize=9, leading=12)
    p = lambda text: Paragraph(escape(str(text)), style)
    story = [
        p("KẾT QUẢ ĐÁNH GIÁ CIS CASSANDRA"),
        Spacer(1, 12),
        p("CIS Apache Cassandra 4.0 Benchmark v1.3.0"),
        p(summary_text(summarize_results(rows))),
        Spacer(1, 12),
    ]
    if any("FIXTURE" in r["evidence"] for r in rows):
        story.append(p("DỮ LIỆU KIỂM THỬ: không phải kết quả từ máy thật."))
    data = [
        [p(x) for x in ["CIS", "A/M", "Đối tượng", "Kết luận", "Kỹ thuật", "Lý do"]]
    ]
    for r in rows:
        badge = Paragraph(
            f'<font color="{COLORS[r["status"]]}">{r["status"]}</font>', style
        )
        data.append(
            [
                p(r["control_id"]),
                p(r["cis_status"]),
                p(r["target"]),
                badge,
                p(r["technical_status"]),
                p(r["reason"]),
            ]
        )
    table = Table(
        data, colWidths=[34, 30, 94, 100, 85, 430], repeatRows=1, hAlign="LEFT"
    )
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#edf2f7")),
            ]
        )
    )
    story.append(table)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(
        str(path),
        pagesize=landscape(A4),
        leftMargin=20,
        rightMargin=20,
        topMargin=20,
        bottomMargin=20,
    ).build(story)
