import logging
import traceback
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal, get_db
from ..models import Document, Exam, ResearchResult, User
from ..schemas import ResearchIn
from ..security import get_current_user, get_owned_exam
from ..serializers import research_out
from ..services import research as rs
from ..services.pipeline import extract_document

router = APIRouter(prefix="/api/exams/{exam_id}/research", tags=["research"])
log = logging.getLogger(__name__)


def run_research(research_id: int, extra_query: str, download_pdfs: bool):
    db = SessionLocal()
    r = db.get(ResearchResult, research_id)
    exam = db.get(Exam, r.exam_id)
    try:
        queries = rs.build_queries(exam, extra_query)
        r.queries = queries
        db.commit()
        results, seen = [], set()
        for q in queries:
            for hit in rs.search(q, n=6):
                url = hit.get("url")
                if url and url not in seen:
                    seen.add(url)
                    results.append({**hit, "query": q})
        pages, pdf_links = [], []
        for hit in results:
            if len(pages) >= settings.RESEARCH_MAX_PAGES and len(pdf_links) >= 6:
                break
            url = hit["url"]
            if url.lower().split("?")[0].endswith(".pdf"):
                pdf_links.append((url, hit.get("title", "")))
                continue
            if len(pages) >= settings.RESEARCH_MAX_PAGES:
                continue
            try:
                text, pdfs = rs.fetch_page_text(url)
                if len(text) > 300:
                    pages.append({"title": hit.get("title", ""), "url": url, "snippet": hit.get("snippet", ""), "text": text})
                pdf_links += [(p, hit.get("title", "")) for p in pdfs]
            except Exception as e:
                log.info("fetch failed %s: %s", url, e)
        r.sources = [{"id": i + 1, "title": p["title"], "url": p["url"], "snippet": p["snippet"][:300]} for i, p in enumerate(pages)]
        db.commit()

        downloaded = []
        if download_pdfs:
            folder = settings.UPLOAD_DIR / str(exam.id)
            folder.mkdir(parents=True, exist_ok=True)
            existing = {d.source_url for d in exam.documents if d.source_url}
            for url, title in list(dict.fromkeys(pdf_links))[:8]:
                if url in existing:
                    continue
                got = rs.download_pdf(url)
                if not got:
                    continue
                data, name = got
                path = folder / f"{uuid.uuid4().hex[:8]}_{name}"
                path.write_bytes(data)
                d = Document(exam_id=exam.id, filename=f"[web] {name}", stored_path=str(path), doc_type=rs.classify_pdf_name(name, title),
                             source_url=url, size_bytes=len(data))
                db.add(d)
                db.commit()
                extract_document(db, d)
                downloaded.append(d.id)
        r.downloaded_document_ids = downloaded

        syn = rs.synthesise(exam, pages)
        r.summary = syn["summary"]
        r.important_topics = syn["important_topics"]
        r.important_questions = syn["important_questions"]
        known = {m.get("url") for m in syn["materials"]}
        r.materials = syn["materials"] + [{"title": t or u.rsplit("/", 1)[-1], "url": u, "type": "pdf", "why": "PDF found during research"}
                                          for u, t in dict.fromkeys(pdf_links) if u not in known][:15]
        r.status = "done"
        if downloaded and exam.analysis_status == "done":
            exam.analysis_status = "stale"
        db.commit()
    except Exception as e:
        log.error("research failed: %s", traceback.format_exc())
        db.rollback()
        r = db.get(ResearchResult, research_id)
        r.status, r.error = "failed", str(e)
        db.commit()
    finally:
        db.close()


@router.post("")
def start(exam_id: int, body: ResearchIn, bg: BackgroundTasks, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    if any(r.status == "running" for r in exam.research):
        raise HTTPException(409, "A research run is already in progress")
    r = ResearchResult(exam_id=exam.id, status="running")
    db.add(r)
    db.commit()
    dl = settings.RESEARCH_DOWNLOAD_PDFS if body.download_pdfs is None else body.download_pdfs
    bg.add_task(run_research, r.id, body.extra_query, dl)
    return research_out(r)


@router.get("")
def list_runs(exam_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    rows = db.scalars(select(ResearchResult).where(ResearchResult.exam_id == exam.id).order_by(ResearchResult.created_at.desc()))
    return [research_out(r) for r in rows]
