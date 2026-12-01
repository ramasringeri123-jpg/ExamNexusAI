"""Generates the downloadable 'Study Pack' PDF with ReportLab."""
from __future__ import annotations

import re
from datetime import datetime
from html import escape
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

INDIGO = colors.HexColor("#4338CA")
BAND_COLORS = {"high": colors.HexColor("#DC2626"), "medium": colors.HexColor("#D97706"), "low": colors.HexColor("#6B7280")}

styles = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=styles["Heading1"], textColor=INDIGO, fontSize=18, spaceAfter=8)
H2 = ParagraphStyle("H2", parent=styles["Heading2"], textColor=INDIGO, fontSize=14, spaceBefore=10, spaceAfter=6)
H3 = ParagraphStyle("H3", parent=styles["Heading3"], fontSize=11.5, spaceBefore=6, spaceAfter=3)
BODY = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=10.5, leading=14.5)
SMALL = ParagraphStyle("Small", parent=BODY, fontSize=9, leading=12, textColor=colors.HexColor("#4B5563"))
CELL = ParagraphStyle("Cell", parent=BODY, fontSize=9.5, leading=12)
TITLE = ParagraphStyle("Title", parent=H1, fontSize=28, alignment=TA_CENTER, spaceAfter=14)
CENTER = ParagraphStyle("Center", parent=BODY, alignment=TA_CENTER)


def _p(text, style=BODY):
    return Paragraph(escape(str(text or "")).replace("\n", "<br/>"), style)


def _md_to_flow(md: str) -> list:
    """Very small Markdown → ReportLab converter (headings, bullets, bold, code blocks)."""
    flow, in_code, code = [], False, []
    for line in md.splitlines():
        if line.strip().startswith("```"):
            if in_code:
                flow.append(Table([[Paragraph("<br/>".join(escape(c) for c in code) or " ", SMALL)]], colWidths=[170 * mm],
                                  style=[("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F3F4F6")), ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB"))]))
                code = []
            in_code = not in_code
            continue
        if in_code:
            code.append(line)
            continue
        s = line.rstrip()
        if not s.strip():
            flow.append(Spacer(1, 3))
            continue
        txt = escape(s.lstrip("#>- *").strip()) if s.lstrip().startswith(("#", ">", "- ", "* ")) else escape(s)
        txt = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", txt)
        txt = re.sub(r"`(.+?)`", r"<font face='Courier'>\1</font>", txt)
        if s.startswith("#"):
            flow.append(Paragraph(txt, H3))
        elif re.match(r"^\s*([-*]|\d+\.)\s", s):
            flow.append(Paragraph(re.sub(r"^\s*\d+\.\s*", "", txt), BODY, bulletText="•"))
        elif s.startswith("|"):
            flow.append(Paragraph(txt, SMALL))
        else:
            flow.append(Paragraph(txt, BODY))
    return flow


def _table(rows, widths, header_bg=INDIGO):
    t = Table(rows, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), header_bg), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#D1D5DB")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
    ]))
    return t


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#6B7280"))
    canvas.drawString(15 * mm, 10 * mm, "ExamNexus AI — Study Pack  |  Scores are historical estimates, not guarantees.")
    canvas.drawRightString(195 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_report(path: Path, exam, topics, clusters, marks_summary, research, answers: dict[int, dict]) -> Path:
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=18 * mm,
                            title=f"{exam.name} – Study Pack", author="ExamNexus AI")
    f: list = []

    # cover
    f += [Spacer(1, 50 * mm), Paragraph("ExamNexus AI", ParagraphStyle("brand", parent=CENTER, textColor=INDIGO, fontSize=14)),
          Paragraph(escape(exam.name), TITLE), _p(" • ".join(x for x in [exam.subject, exam.university, exam.course_code] if x), CENTER),
          Spacer(1, 6), _p(f"Exam date: {exam.exam_date or 'not set'}", CENTER),
          _p(f"Generated {datetime.now():%d %b %Y, %H:%M}", CENTER), Spacer(1, 25 * mm),
          _p("How to read this pack: 'High / Medium / Low' bands and appearance scores are computed only from the previous "
             "papers you uploaded (frequency, recency, repetition interval, topic recurrence, marks). They show historical "
             "patterns — they are not a guarantee of what will be asked. Cover the full syllabus.", SMALL), PageBreak()]

    # 1. topics
    f.append(Paragraph("1. Topic importance (historical)", H1))
    rows = [["#", "Topic", "Unit", "Band", "Score", "Qs", "Avg marks", "Years"]]
    for i, t in enumerate(topics, 1):
        st = t.stats or {}
        rows.append([str(i), Paragraph(escape(t.name), CELL), Paragraph(escape(t.unit or "—"), CELL),
                     Paragraph(f"<font color='{BAND_COLORS[t.band].hexval()}'><b>{t.band.upper()}</b></font>", CELL),
                     f"{t.score * 100:.0f}%", str(st.get("question_count", 0)), str(st.get("avg_marks") or "—"),
                     Paragraph(", ".join(map(str, st.get("years", []))), CELL)])
    f.append(_table(rows, [8 * mm, 50 * mm, 34 * mm, 18 * mm, 14 * mm, 10 * mm, 16 * mm, 30 * mm]))

    # 2. marks
    f += [Spacer(1, 8), Paragraph("2. Marks distribution", H2)]
    mrows = [["Marks", "Questions", "Share"]]
    total = sum(marks_summary.values()) or 1
    for k, v in sorted(marks_summary.items(), key=lambda kv: (kv[0] == "unknown", int(kv[0]) if kv[0].isdigit() else 999)):
        mrows.append([k, str(v), f"{v * 100 / total:.0f}%"])
    f.append(_table(mrows, [30 * mm, 30 * mm, 30 * mm]))
    f.append(PageBreak())

    # 3. repeated questions
    f.append(Paragraph("3. Most repeated & high-probability questions", H1))
    rows = [["#", "Question", "Times", "Years", "Marks", "Band"]]
    for i, c in enumerate(clusters[:60], 1):
        rows.append([str(i), Paragraph(escape(c.representative), CELL), str(c.count), Paragraph(", ".join(map(str, c.years)), CELL),
                     str(c.common_marks or "—"), Paragraph(f"<font color='{BAND_COLORS[c.band].hexval()}'><b>{c.band.upper()}</b></font>", CELL)])
    f.append(_table(rows, [8 * mm, 100 * mm, 13 * mm, 30 * mm, 13 * mm, 16 * mm]))
    f.append(PageBreak())

    # 4. topic-wise question bank
    f.append(Paragraph("4. Topic-wise question bank", H1))
    by_topic: dict[int | None, list] = {}
    for c in clusters:
        by_topic.setdefault(c.topic_id, []).append(c)
    for t in topics:
        cs = by_topic.get(t.id, [])
        if not cs:
            continue
        block = [Paragraph(f"{escape(t.name)} <font size=9 color='#6B7280'>({t.band}, {len(cs)} questions)</font>", H2)]
        for c in cs[:25]:
            meta = f" — {c.common_marks}M" if c.common_marks else ""
            yrs = f" [{', '.join(map(str, c.years))}]" if c.years else ""
            block.append(Paragraph(escape(c.representative) + f"<font size=8 color='#6B7280'>{escape(meta + yrs)}</font>", BODY, bulletText="•"))
        f.append(KeepTogether(block[:6]))
        f += block[6:]

    # 5. answers
    if answers:
        f += [PageBreak(), Paragraph("5. Model answers for top questions", H1)]
        for i, c in enumerate(clusters, 1):
            a = answers.get(c.id)
            if not a:
                continue
            f.append(Paragraph(f"Q{i}. {escape(c.representative)} <font size=9 color='#6B7280'>({c.common_marks or '?'} marks)</font>", H2))
            f += _md_to_flow(a["answer"])
            f.append(Spacer(1, 8))

    # 6. web research
    if research:
        f += [PageBreak(), Paragraph("6. Web research findings", H1)]
        if research.summary:
            f.append(_p(research.summary))
        if research.important_topics:
            f.append(Paragraph("Important topics found online", H2))
            for t in research.important_topics:
                f.append(Paragraph(f"<b>{escape(str(t.get('topic', '')))}</b> — {escape(str(t.get('why', '')))}", BODY, bulletText="•"))
        if research.important_questions:
            f.append(Paragraph("Important questions found online", H2))
            for q in research.important_questions:
                m = f" ({q['marks']} marks)" if q.get("marks") else ""
                f.append(Paragraph(escape(str(q.get("question", ""))) + escape(m), BODY, bulletText="•"))
        if research.materials:
            f.append(Paragraph("Study materials & sources", H2))
            for m in research.materials:
                url = escape(str(m.get("url", "")))
                f.append(Paragraph(f"<b>{escape(str(m.get('title', '')))}</b> <font size=8>[{escape(str(m.get('type', '')))}]</font><br/>"
                                   f"<link href='{url}' color='blue'>{url}</link>", SMALL, bulletText="•"))

    doc.build(f, onFirstPage=_footer, onLaterPages=_footer)
    return path
