"""Web research: searches the internet for the exam, collects public pages and PDFs,
and synthesises important topics, likely questions and study materials.

Search providers: DuckDuckGo (no key, via `ddgs`), Tavily or Serper (API key).
Downloaded PDFs (previous papers / notes found online) are added to the exam as
documents so they flow through the same analysis pipeline.
"""
from __future__ import annotations

import logging
import re
import uuid
from urllib.parse import urlparse

import httpx

from ..config import settings
from . import llm
from .question_extractor import extract_question_like_sentences

log = logging.getLogger(__name__)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ExamNexusAI/1.0 (study research bot)"}
MAX_PDF_BYTES = 15 * 1024 * 1024


def build_queries(exam, extra: str = "") -> list[str]:
    subj = exam.subject or exam.name
    uni = exam.university
    code = exam.course_code
    base = " ".join(x for x in [uni, code, subj] if x).strip()
    if exam.exam_type == "competitive":
        qs = [f"{exam.name} {subj} previous year question papers pdf", f"{exam.name} {subj} important topics",
              f"{exam.name} syllabus {subj}", f"{exam.name} {subj} most repeated questions", f"{exam.name} {subj} study material notes pdf"]
    else:
        qs = [f"{base} previous year question papers pdf", f"{base} important questions", f"{uni} {subj} syllabus".strip(),
              f"{subj} important questions with answers", f"{subj} lecture notes pdf"]
    if extra.strip():
        qs.insert(0, extra.strip())
    seen, out = set(), []
    for q in qs:
        q = re.sub(r"\s+", " ", q).strip()
        if q and q.lower() not in seen:
            seen.add(q.lower())
            out.append(q)
    return out


# ---------------------------------------------------------------- search providers
def search(query: str, n: int = 6) -> list[dict]:
    try:
        if settings.SEARCH_PROVIDER == "tavily" and settings.SEARCH_API_KEY:
            r = httpx.post("https://api.tavily.com/search", json={"api_key": settings.SEARCH_API_KEY, "query": query, "max_results": n}, timeout=30)
            r.raise_for_status()
            return [{"title": x.get("title", ""), "url": x["url"], "snippet": x.get("content", "")} for x in r.json().get("results", [])]
        if settings.SEARCH_PROVIDER == "serper" and settings.SEARCH_API_KEY:
            r = httpx.post("https://google.serper.dev/search", headers={"X-API-KEY": settings.SEARCH_API_KEY}, json={"q": query, "num": n}, timeout=30)
            r.raise_for_status()
            return [{"title": x.get("title", ""), "url": x["link"], "snippet": x.get("snippet", "")} for x in r.json().get("organic", [])]
        try:
            from ddgs import DDGS
        except ImportError:  # older package name
            from duckduckgo_search import DDGS
        hits = DDGS().text(query, max_results=n) or []
        return [{"title": x.get("title", ""), "url": x.get("href") or x.get("url"), "snippet": x.get("body", "")} for x in hits]
    except Exception as e:
        log.warning("search failed for %r: %s", query, e)
        return []


def fetch_page_text(url: str) -> tuple[str, list[str]]:
    """Returns (visible text, pdf links found on the page)."""
    from bs4 import BeautifulSoup

    r = httpx.get(url, headers=UA, timeout=20, follow_redirects=True)
    r.raise_for_status()
    if "html" not in r.headers.get("content-type", ""):
        return "", []
    soup = BeautifulSoup(r.text, "html.parser")
    for t in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript"]):
        t.decompose()
    pdfs = []
    for a in soup.find_all("a", href=True):
        href = httpx.URL(str(r.url)).join(a["href"])
        if str(href).lower().split("?")[0].endswith(".pdf"):
            pdfs.append(str(href))
    text = "\n".join(line.strip() for line in soup.get_text("\n").splitlines() if line.strip())
    return text[:40000], list(dict.fromkeys(pdfs))[:10]


def download_pdf(url: str) -> tuple[bytes, str] | None:
    try:
        with httpx.stream("GET", url, headers=UA, timeout=40, follow_redirects=True) as r:
            r.raise_for_status()
            data = b""
            for chunk in r.iter_bytes():
                data += chunk
                if len(data) > MAX_PDF_BYTES:
                    return None
        if not data.startswith(b"%PDF"):
            return None
        name = urlparse(url).path.rsplit("/", 1)[-1] or f"web_{uuid.uuid4().hex[:6]}.pdf"
        return data, re.sub(r"[^\w.\-]", "_", name)[:120]
    except Exception as e:
        log.info("pdf download failed %s: %s", url, e)
        return None


def classify_pdf_name(name: str, title: str = "") -> str:
    s = f"{name} {title}".lower()
    if re.search(r"question|paper|pyq|exam|qp|model|previous|\b20\d\d\b", s):
        return "question_paper"
    if "syllabus" in s or "curriculum" in s:
        return "syllabus"
    return "web_material"


# ---------------------------------------------------------------- synthesis
SYNTH_SYSTEM = """You are an expert exam-preparation researcher. From the web excerpts provided, identify what a student
must study for the given exam. Only use information present in the excerpts; do not invent sources.
Return JSON with keys:
  "summary": 4-6 sentence overview of the exam pattern and what matters most,
  "important_topics": [{"topic": str, "why": str, "source_ids": [int]}],   (8-15 items)
  "important_questions": [{"question": str, "marks": int|null, "topic": str, "source_ids": [int]}],  (15-30 items)
  "materials": [{"title": str, "url": str, "type": "notes|question_paper|syllabus|video|book|other", "why": str}]"""


def synthesise(exam, pages: list[dict]) -> dict:
    if llm.is_enabled() and pages:
        excerpts = "\n\n".join(f"[{i + 1}] {p['title']} ({p['url']})\n{p['text'][:3500]}" for i, p in enumerate(pages[:10]))
        user = (f"EXAM: {exam.name}\nTYPE: {exam.exam_type}\nUNIVERSITY/BOARD: {exam.university}\nSUBJECT: {exam.subject}\n"
                f"SYLLABUS (from student, may be empty):\n{exam.syllabus_text[:3000]}\n\nWEB EXCERPTS:\n{excerpts}")
        try:
            data = llm.chat_json(SYNTH_SYSTEM, user, max_tokens=3500)
            return {
                "summary": data.get("summary", ""),
                "important_topics": data.get("important_topics", [])[:20],
                "important_questions": data.get("important_questions", [])[:40],
                "materials": data.get("materials", [])[:25],
            }
        except llm.LLMError as e:
            log.warning("LLM synthesis failed: %s", e)

    # extractive fallback
    questions, seen = [], set()
    for i, p in enumerate(pages):
        for q in extract_question_like_sentences(p["text"], limit=15):
            k = q.lower()[:80]
            if k not in seen:
                seen.add(k)
                questions.append({"question": q, "marks": None, "topic": "", "source_ids": [i + 1]})
    return {
        "summary": "Collected public pages for this exam. Configure an LLM key in backend/.env for an AI-written summary and ranked topic list.",
        "important_topics": [],
        "important_questions": questions[:40],
        "materials": [{"title": p["title"], "url": p["url"], "type": "other", "why": p.get("snippet", "")[:200]} for p in pages],
    }
