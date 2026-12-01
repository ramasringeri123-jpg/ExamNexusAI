import re
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Cluster, Question, ResearchResult, Topic, User
from ..schemas import ReportIn
from ..security import get_current_user, get_owned_exam
from ..services.pdf_report import build_report
from .qa import answer_cached

router = APIRouter(prefix="/api/exams/{exam_id}/report", tags=["reports"])


@router.post("")
def make_report(exam_id: int, body: ReportIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    topics = list(db.scalars(select(Topic).where(Topic.exam_id == exam.id).order_by(Topic.score.desc())))
    clusters = list(db.scalars(select(Cluster).where(Cluster.exam_id == exam.id).order_by(Cluster.score.desc())))
    research = db.scalar(select(ResearchResult).where(ResearchResult.exam_id == exam.id, ResearchResult.status == "done")
                         .order_by(ResearchResult.created_at.desc()))
    if not clusters and not research:
        raise HTTPException(400, "Run the analysis or web research first")
    qs = list(db.scalars(select(Question).where(Question.exam_id == exam.id)))
    marks_summary = dict(Counter(str(q.marks) if q.marks else "unknown" for q in qs))

    answers = {}
    if body.include_answers:
        for c in clusters[: body.answer_count]:
            answers[c.id] = answer_cached(db, exam, c.representative, c.common_marks)

    safe = re.sub(r"[^\w\-]+", "_", exam.name)[:60] or "exam"
    path = settings.REPORT_DIR / f"{exam.id}_{safe}_study_pack.pdf"
    build_report(path, exam, topics, clusters, marks_summary, research, answers)
    return {"ready": True, "filename": path.name}


@router.get("")
def download(exam_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    matches = sorted(settings.REPORT_DIR.glob(f"{exam.id}_*_study_pack.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not matches:
        raise HTTPException(404, "Generate the report first")
    return FileResponse(matches[0], media_type="application/pdf", filename=matches[0].name)
