"""Stage 11–12: RAG retrieval and grounded, mark-based answer generation.

Index: per-exam FAISS (inner product on normalised vectors) stored on disk.
Falls back to a NumPy matrix if faiss is not installed.
Chunking: LangChain RecursiveCharacterTextSplitter (falls back to a simple splitter).
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path

import numpy as np

from ..config import settings
from . import embeddings, llm
from .extraction import strip_page_markers

log = logging.getLogger(__name__)

STUDY_DOC_TYPES = {"notes", "textbook", "web_material", "syllabus"}

MARK_GUIDE = {
    2: "2 marks: 2–4 crisp sentences (40–60 words). A precise definition plus one example or key point.",
    5: "5 marks: about 150–200 words. Short intro, 4–5 key points as bullets, one small example.",
    7: "7 marks: about 250–300 words. Intro, 5–6 explained points, an example, one-line conclusion.",
    8: "8 marks: about 300–350 words. Intro, 6 explained points with sub-headings, an example, conclusion.",
    10: "10 marks: about 400–500 words. Introduction, sub-headings, explanation, a described diagram/table, worked example, advantages/limitations where relevant, conclusion.",
    15: "15 marks: about 650–800 words. Full structured essay: introduction, multiple headed sections, diagrams described, worked example(s), comparison table if relevant, conclusion.",
    20: "20 marks: about 900–1100 words. Comprehensive essay with all sections of a 15-mark answer plus applications and deeper analysis.",
}


def guide_for(marks: int | None) -> str:
    if not marks:
        return "Unknown marks: write a clear, well-structured answer of about 250 words."
    nearest = min(MARK_GUIDE, key=lambda m: abs(m - marks))
    return MARK_GUIDE[nearest] + (f" (Question is worth {marks} marks.)" if nearest != marks else "")


# ------------------------------------------------------------------ chunking
def split_text(text: str, chunk_size: int = 900, overlap: int = 150) -> list[str]:
    text = strip_page_markers(text)
    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        return [c for c in RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=overlap).split_text(text) if c.strip()]
    except Exception:
        paras = re.split(r"\n\s*\n", text)
        chunks, cur = [], ""
        for p in paras:
            if len(cur) + len(p) > chunk_size and cur:
                chunks.append(cur)
                cur = cur[-overlap:]
            cur += "\n" + p
        if cur.strip():
            chunks.append(cur)
        return chunks


# ------------------------------------------------------------------ index
def _dir(exam_id: int) -> Path:
    d = settings.INDEX_DIR / str(exam_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def build_index(exam_id: int, documents: list) -> int:
    """documents: Document ORM objects. Returns number of chunks indexed."""
    chunks, meta = [], []
    for doc in documents:
        if not doc.text:
            continue
        # question papers are included too (useful context), but study material is preferred at query time
        for i, c in enumerate(split_text(doc.text)):
            chunks.append(c)
            meta.append({"doc_id": doc.id, "filename": doc.filename, "doc_type": doc.doc_type, "chunk": i, "source_url": doc.source_url})
    d = _dir(exam_id)
    if not chunks:
        for f in d.glob("*"):
            f.unlink()
        return 0
    vecs = embeddings.embed(chunks)
    (d / "chunks.json").write_text(json.dumps({"chunks": chunks, "meta": meta, "backend": embeddings.backend_name()}), encoding="utf-8")
    try:
        import faiss

        index = faiss.IndexFlatIP(vecs.shape[1])
        index.add(vecs)
        faiss.write_index(index, str(d / "index.faiss"))
        (d / "vectors.npy").unlink(missing_ok=True)
    except Exception:
        np.save(d / "vectors.npy", vecs)
    return len(chunks)


def retrieve(exam_id: int, query: str, k: int = 6) -> list[dict]:
    d = _dir(exam_id)
    cj = d / "chunks.json"
    if not cj.exists():
        return []
    data = json.loads(cj.read_text(encoding="utf-8"))
    chunks, meta = data["chunks"], data["meta"]
    if data.get("backend") == "tfidf" or embeddings.backend_name() == "tfidf":
        mat, q = embeddings.embed_query_against(chunks, query)
        scores = mat @ q
        order = np.argsort(-scores)[: k * 3]
        hits = [(int(i), float(scores[i])) for i in order]
    elif (d / "index.faiss").exists():
        import faiss

        index = faiss.read_index(str(d / "index.faiss"))
        q = embeddings.embed([query])
        D, I = index.search(q, min(k * 3, len(chunks)))
        hits = [(int(i), float(s)) for i, s in zip(I[0], D[0]) if i >= 0]
    else:
        mat = np.load(d / "vectors.npy")
        q = embeddings.embed([query])[0]
        scores = mat @ q
        order = np.argsort(-scores)[: k * 3]
        hits = [(int(i), float(scores[i])) for i in order]

    # prefer study material over raw question papers
    ranked = sorted(hits, key=lambda h: -(h[1] + (0.05 if meta[h[0]]["doc_type"] in STUDY_DOC_TYPES else 0)))
    out = []
    for i, s in ranked[:k]:
        out.append({"text": chunks[i], "score": round(s, 4), **meta[i]})
    return out


# ------------------------------------------------------------------ answering
SYSTEM_PROMPT = """You are ExamNexus AI, an expert university examiner and tutor.
Write exam-ready answers that score full marks.
Rules:
- Ground every factual statement in the provided CONTEXT. Cite sources inline like [S1], [S2].
- If the context does not cover something essential, you may add standard textbook knowledge but mark that sentence with [general].
- Never invent references, page numbers or data.
- Follow the length/structure guide for the marks exactly. Use Markdown headings, bullet points, and tables where useful.
- For diagrams, describe them in a fenced block titled 'Diagram' so the student can draw them.
- End with a 'Key points to remember' list of 3–5 bullets."""


def question_key(question: str, marks: int | None) -> str:
    return hashlib.sha256(f"{question.strip().lower()}|{marks}".encode()).hexdigest()


def answer(exam_id: int, question: str, marks: int | None, subject: str = "", k: int = 6) -> dict:
    hits = retrieve(exam_id, question, k=k)
    sources = [
        {"id": f"S{i + 1}", "filename": h["filename"], "doc_type": h["doc_type"], "score": h["score"], "excerpt": h["text"][:400], "source_url": h.get("source_url", "")}
        for i, h in enumerate(hits)
    ]
    if llm.is_enabled():
        context = "\n\n".join(f"[S{i + 1}] ({h['filename']})\n{h['text']}" for i, h in enumerate(hits)) or "(no study material uploaded)"
        user = (
            f"SUBJECT: {subject or 'n/a'}\nQUESTION: {question}\nMARKS GUIDE: {guide_for(marks)}\n\n"
            f"CONTEXT:\n{context}\n\nWrite the answer now."
        )
        try:
            text = llm.chat(SYSTEM_PROMPT, user)
            return {"answer": text, "sources": sources, "generated_by": f"{llm.describe()['provider']}:{llm.describe()['model']}", "grounded": bool(hits)}
        except llm.LLMError as e:
            log.warning("LLM failed, falling back to extractive answer: %s", e)
            fallback_note = f"\n\n> ⚠️ The LLM call failed ({e}). Showing retrieved material instead."
    else:
        fallback_note = "\n\n> ℹ️ No LLM is configured, so this is an *extractive* answer built from your material. Add an LLM key in `backend/.env` for full written answers."

    if not hits:
        return {"answer": "No study material found for this question. Upload notes/textbooks or run Web Research first." + fallback_note,
                "sources": [], "generated_by": "extractive", "grounded": False}
    bullets = []
    qwords = set(re.findall(r"[a-z]{4,}", question.lower()))
    for i, h in enumerate(hits[:4]):
        sents = re.split(r"(?<=[.!?])\s+", h["text"].replace("\n", " "))
        best = sorted(sents, key=lambda s: -len(qwords & set(re.findall(r"[a-z]{4,}", s.lower()))))[:3]
        bullets.extend(f"- {s.strip()} [S{i + 1}]" for s in best if len(s.strip()) > 30)
    md = f"### Relevant points from your material\n" + "\n".join(bullets[: 4 + (marks or 5)]) + f"\n\n**Answer guide:** {guide_for(marks)}" + fallback_note
    return {"answer": md, "sources": sources, "generated_by": "extractive", "grounded": True}
