from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AnswerCache, Cluster, User
from ..schemas import AskIn
from ..security import get_current_user, get_owned_exam
from ..services import rag

router = APIRouter(prefix="/api/exams/{exam_id}", tags=["rag"])


def answer_cached(db: Session, exam, question: str, marks: int | None, use_cache: bool = True) -> dict:
    key = rag.question_key(question, marks)
    if use_cache:
        hit = db.scalar(select(AnswerCache).where(AnswerCache.exam_id == exam.id, AnswerCache.question_key == key))
        if hit:
            return {"answer": hit.answer, "sources": hit.sources, "generated_by": hit.generated_by, "cached": True, "marks": marks}
    res = rag.answer(exam.id, question, marks, subject=exam.subject or exam.name)
    if res["generated_by"] != "extractive":
        old = db.scalar(select(AnswerCache).where(AnswerCache.exam_id == exam.id, AnswerCache.question_key == key))
        if old:
            db.delete(old)
        db.add(AnswerCache(exam_id=exam.id, question_key=key, question=question, marks=marks, answer=res["answer"],
                           sources=res["sources"], generated_by=res["generated_by"]))
        db.commit()
    return {**res, "cached": False, "marks": marks}


@router.post("/ask")
def ask(exam_id: int, body: AskIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    return answer_cached(db, exam, body.question.strip(), body.marks, body.use_cache)


@router.post("/clusters/{cluster_id}/answer")
def answer_cluster(exam_id: int, cluster_id: int, regenerate: bool = False, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    c = db.get(Cluster, cluster_id)
    if not c or c.exam_id != exam.id:
        raise HTTPException(404, "Question group not found")
    return answer_cached(db, exam, c.representative, c.common_marks, use_cache=not regenerate)
