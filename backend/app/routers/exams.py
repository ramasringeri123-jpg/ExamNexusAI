from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Cluster, Document, Exam, Question, Topic, User
from ..schemas import ExamIn, ExamPatch
from ..security import get_current_user, get_owned_exam
from ..serializers import exam_out
from ..services.pipeline import run_full_pipeline

router = APIRouter(prefix="/api/exams", tags=["exams"])


def _counts(db: Session, exam_id: int) -> dict:
    def c(model, *extra):
        return db.scalar(select(func.count()).select_from(model).where(model.exam_id == exam_id, *extra)) or 0

    return {
        "documents": c(Document), "question_papers": c(Document, Document.doc_type == "question_paper"),
        "questions": c(Question), "clusters": c(Cluster), "repeated_clusters": c(Cluster, Cluster.count > 1),
        "topics": c(Topic),
    }


@router.get("")
def list_exams(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exams = db.scalars(select(Exam).where(Exam.user_id == user.id).order_by(Exam.created_at.desc())).all()
    return [exam_out(e, _counts(db, e.id)) for e in exams]


@router.post("")
def create_exam(body: ExamIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    e = Exam(user_id=user.id, **body.model_dump())
    db.add(e)
    db.commit()
    return exam_out(e, _counts(db, e.id))


@router.get("/{exam_id}")
def get_exam(exam_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    e = get_owned_exam(exam_id, user, db)
    return exam_out(e, _counts(db, e.id))


@router.patch("/{exam_id}")
def update_exam(exam_id: int, body: ExamPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    e = get_owned_exam(exam_id, user, db)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(e, k, v)
    db.commit()
    return exam_out(e, _counts(db, e.id))


@router.delete("/{exam_id}")
def delete_exam(exam_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    e = get_owned_exam(exam_id, user, db)
    db.delete(e)
    db.commit()
    return {"ok": True}


@router.post("/{exam_id}/analyze")
def analyze(exam_id: int, bg: BackgroundTasks, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    e = get_owned_exam(exam_id, user, db)
    if e.analysis_status == "running":
        raise HTTPException(409, "Analysis is already running")
    if not e.documents:
        raise HTTPException(400, "Upload at least one document first")
    e.analysis_status, e.analysis_stage, e.analysis_progress = "running", "Queued…", 0
    db.commit()
    bg.add_task(run_full_pipeline, e.id)
    return exam_out(e)


@router.get("/{exam_id}/status")
def status(exam_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    e = get_owned_exam(exam_id, user, db)
    return {"status": e.analysis_status, "stage": e.analysis_stage, "progress": e.analysis_progress, "error": e.analysis_error}
