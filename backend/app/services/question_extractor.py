"""Stage 3–4: Question extraction, cleaning and normalization.

Heuristic parser that handles the common Indian-university and competitive-exam formats:

    PART – A (10 x 2 = 20 Marks)
    1. Define a DFA.
    2. What is an ε-NFA?
    PART – B (5 x 13 = 65 Marks)
    11. (a) Construct a DFA equivalent to the NFA ...        (13)
        OR
        (b) (i) Prove that ...  (7)   (ii) Explain ...  (6)
    Q3 a) Explain the pumping lemma. [10 Marks]
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from ..config import settings

# ------------------------------------------------------------------ regexes
YEAR_RE = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")
SECTION_RE = re.compile(r"^\s*(PART|SECTION|GROUP|UNIT|MODULE)\s*[-–—:.]?\s*([A-Z]|[IVX]+|\d+)\b", re.I)
SECTION_MARKS_RE = re.compile(r"\(?\s*(\d{1,2})\s*[xX×*]\s*(\d{1,2})\s*=\s*\d{1,3}\s*(?:marks?)?\s*\)?", re.I)
EACH_QUESTION_MARKS_RE = re.compile(r"each\s+(?:question\s+)?carr(?:y|ies)\s+(\d{1,2})\s*marks?", re.I)

# start of a new question: "1.", "1)", "Q1", "Q.1", "Q 1.", "11. (a)", "(a)", "a)", "(i)", "i)"
MAIN_Q_RE = re.compile(r"^\s*(?:Q(?:uestion)?\s*\.?\s*(\d{1,2})|(\d{1,2}))\s*[\.\):\-]?\s+(?=\S)", re.I)
MAIN_Q_ONLY_RE = re.compile(r"^\s*(?:Q(?:uestion)?\s*\.?\s*\d{1,2}|\d{1,2})\s*[\.\):\-]?\s*$", re.I)
SUB_Q_RE = re.compile(r"^\s*\(?([a-h])\s*[\)\.]\s*(?=\S)")
ROMAN_Q_RE = re.compile(r"^\s*\(?((?:i|ii|iii|iv|v|vi|vii|viii))\s*\)\s*(?=\S)", re.I)

# marks at end: "(13)", "[10 Marks]", "(5 M)", "10M", "- 8 marks", "(CO2, BL3) (7)"
TRAILING_MARKS_RE = re.compile(
    r"(?:[\(\[]\s*(\d{1,2})\s*(?:marks?|m)?\s*[\)\]]|\b(\d{1,2})\s*(?:marks?|m)\b\.?)\s*$", re.I
)
INLINE_MARKS_RE = re.compile(r"[\(\[]\s*(\d{1,2})\s*(?:marks?|m)\s*[\)\]]|\b(\d{1,2})\s*marks?\b", re.I)

NOISE_PATTERNS = [
    r"^\s*(?:time|duration)\s*[:\-]", r"max(?:imum)?\.?\s*marks", r"^\s*answer\s+(?:all|any)", r"^\s*note\s*[:\-]",
    r"^\s*(?:or|\(or\))\s*$", r"reg(?:ister|\.)?\s*no", r"roll\s*no", r"question\s*paper\s*code", r"^\s*\*+\s*$",
    r"^\s*page\s+\d+", r"^\s*\d+\s*$", r"^\s*all\s+the\s+best", r"^\s*instructions?", r"^\s*\[\[PAGE \d+\]\]",
    r"^\s*b\.?\s*e\.?|b\.?\s*tech\.?\s*degree", r"semester\s+examination", r"^\s*turn\s+over",
]
NOISE_RE = re.compile("|".join(NOISE_PATTERNS), re.I)
QUESTION_WORDS = re.compile(
    r"\b(what|why|how|define|explain|describe|discuss|derive|prove|show|construct|design|draw|write|list|"
    r"state|compare|differentiate|distinguish|give|find|calculate|compute|evaluate|solve|determine|illustrate|"
    r"outline|enumerate|justify|convert|minimize|obtain|simplify|analy[sz]e|mention|elaborate|briefly|"
    r"consider|let|is|are|can|does|which|when|where|implement|develop|identify)\b",
    re.I,
)

STOPWORDS = set(
    "a an the of in on for to and or with by is are be as at from that this these those its it into using "
    "given following any each your you their there what which how why when where briefly brief detail detailed "
    "neat sketch suitable example examples with help".split()
)


@dataclass
class RawQuestion:
    label: str
    text: str
    marks: int | None
    section: str
    year: int | None
    normalized: str = field(default="")


# ------------------------------------------------------------------ helpers
def detect_year(text: str, filename: str = "") -> int | None:
    m = YEAR_RE.findall(filename)
    if m:
        return int(m[-1])
    head = text[:3000]
    # prefer "May 2023", "Nov/Dec 2022", "2022-23" style matches near the top
    session = re.search(
        r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s*[/\-–]?\s*(?:[a-z]+\s*)?(19[89]\d|20[0-4]\d)", head, re.I
    )
    if session:
        return int(session.group(1))
    years = YEAR_RE.findall(head)
    if years:
        return int(Counter(years).most_common(1)[0][0])
    return None


def snap_marks(m: int | None) -> int | None:
    if m is None or m <= 0 or m > 30:
        return None
    if m in settings.MARK_CATEGORIES:
        return m
    # keep odd university schemes (e.g. 13, 16) as-is; they are still useful
    return m


def normalize(text: str) -> str:
    t = text.lower()
    t = TRAILING_MARKS_RE.sub("", t)
    t = re.sub(r"\((?:co|bl|k|l)\s*\d+[^)]*\)", " ", t)  # (CO2, BL3)
    t = re.sub(r"^\s*(?:q\.?\s*)?\d{1,2}\s*[\.\):]\s*", "", t)
    t = re.sub(r"^\s*\(?[a-h]\)\s*", "", t)
    t = re.sub(r"^\s*\(?(?:i|ii|iii|iv|v|vi)\)\s*", "", t)
    t = re.sub(r"[^a-z0-9εδσλ\s]", " ", t)
    tokens = [w for w in t.split() if w not in STOPWORDS]
    return " ".join(tokens)


def clean(text: str) -> str:
    t = re.sub(r"\s+", " ", text).strip()
    t = re.sub(r"\s+([?.,;:])", r"\1", t)
    t = re.sub(r"\((?:CO|BL|K|L)\s*\d+[^)]*\)", "", t, flags=re.I).strip()
    t = re.sub(r"^\s*(?:Q(?:uestion)?\s*\.?\s*)?\d{1,2}\s*[\.\):\-]\s*", "", t, flags=re.I)
    return t.strip(" -–")


def _strip_trailing_marks(text: str) -> tuple[str, int | None]:
    m = TRAILING_MARKS_RE.search(text)
    if m:
        val = int(m.group(1) or m.group(2))
        if 1 <= val <= 30:
            return text[: m.start()].rstrip(" ,;-"), val
    m2 = INLINE_MARKS_RE.search(text)
    if m2:
        val = int(m2.group(1) or m2.group(2))
        if 1 <= val <= 30:
            return INLINE_MARKS_RE.sub("", text).strip(), val
    return text, None


def _is_valid_question(text: str) -> bool:
    if len(text) < 12 or len(text) > 2500:
        return False
    letters = sum(c.isalpha() for c in text)
    if letters < 8:
        return False
    if NOISE_RE.search(text) and len(text) < 80:
        return False
    return bool(QUESTION_WORDS.search(text)) or text.endswith("?")


# ------------------------------------------------------------------ main
def extract_questions(text: str, year: int | None = None, filename: str = "") -> list[RawQuestion]:
    if year is None:
        year = detect_year(text, filename)

    lines = [ln.rstrip() for ln in text.splitlines()]
    section = ""
    section_marks: int | None = None
    current_main = ""
    buf: list[str] = []
    buf_label = ""
    questions: list[RawQuestion] = []

    def flush():
        nonlocal buf, buf_label
        if not buf:
            return
        raw = " ".join(buf)
        body, marks = _strip_trailing_marks(raw.strip())
        body = clean(body)
        if marks is None:
            marks = section_marks
        if _is_valid_question(body):
            questions.append(RawQuestion(label=buf_label, text=body, marks=snap_marks(marks), section=section, year=year))
        buf, buf_label = [], ""

    for line in lines:
        s = line.strip()
        if not s or s.startswith("[[PAGE"):
            continue

        sec = SECTION_RE.match(s)
        if sec and len(s) < 120:
            flush()
            section = f"{sec.group(1).title()} {sec.group(2).upper()}"
            sm = SECTION_MARKS_RE.search(s)
            section_marks = int(sm.group(2)) if sm else None
            continue
        sm = SECTION_MARKS_RE.search(s)
        if sm and len(s) < 80 and not QUESTION_WORDS.search(s):
            section_marks = int(sm.group(2))
            continue
        em = EACH_QUESTION_MARKS_RE.search(s)
        if em:
            section_marks = int(em.group(1))
            continue
        if re.fullmatch(r"\(?\s*or\s*\)?", s, re.I):
            flush()
            continue
        if NOISE_RE.search(s) and len(s) < 80 and not QUESTION_WORDS.search(s):
            continue

        if MAIN_Q_ONLY_RE.match(s):
            flush()
            current_main = re.sub(r"\D", "", s)
            buf_label = current_main
            continue

        mm = MAIN_Q_RE.match(s)
        if mm:
            flush()
            current_main = mm.group(1) or mm.group(2)
            rest = s[mm.end():]
            sub = SUB_Q_RE.match(rest)
            if sub:
                buf_label = f"{current_main}({sub.group(1)})"
                rest = rest[sub.end():]
                rom = ROMAN_Q_RE.match(rest)
                if rom:
                    buf_label += f"[{rom.group(1).lower()}]"
                    rest = rest[rom.end():]
            else:
                buf_label = current_main
            buf = [rest]
            continue

        sub = SUB_Q_RE.match(s)
        if sub and current_main:
            flush()
            buf_label = f"{current_main}({sub.group(1)})"
            rest = s[sub.end():]
            rom = ROMAN_Q_RE.match(rest)
            if rom:
                buf_label += f"[{rom.group(1).lower()}]"
                rest = rest[rom.end():]
            buf = [rest]
            continue

        rom = ROMAN_Q_RE.match(s)
        if rom and (buf or current_main):
            # roman sub-parts become their own question, keeping the parent label
            parent = buf_label.split("[")[0] if buf_label else current_main
            if buf and len(" ".join(buf).strip()) > 0:
                flush()
            buf_label = f"{parent}[{rom.group(1).lower()}]"
            buf = [s[rom.end():]]
            continue

        if buf or buf_label:
            buf.append(s)

    flush()

    for q in questions:
        q.normalized = normalize(q.text)
    # drop exact duplicates inside the same paper (e.g. header repeated on each page)
    seen: set[str] = set()
    unique = []
    for q in questions:
        if q.normalized in seen:
            continue
        seen.add(q.normalized)
        unique.append(q)
    return unique


def extract_question_like_sentences(text: str, limit: int = 60) -> list[str]:
    """Used for web pages: pull lines that look like exam questions."""
    out: list[str] = []
    for line in re.split(r"[\n\r]+", text):
        s = clean(line)
        if 15 <= len(s) <= 300 and (s.endswith("?") or re.match(QUESTION_WORDS, s.split(" ")[0] if s else "")):
            if _is_valid_question(s):
                out.append(s)
        if len(out) >= limit:
            break
    return out
