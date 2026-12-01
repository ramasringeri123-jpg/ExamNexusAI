import random
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Cluster, Question, Topic, TopicProgress, User
from ..schemas import MasteryIn, PracticeSubmit
from ..security import get_current_user, get_owned_exam
from ..services.recommendations import build_plan, mastery_update

router = APIRouter(prefix="/api/exams/{exam_id}", tags=["study"])


def _progress(db, user_id, exam_id) -> dict[str, TopicProgress]:
    rows = db.scalars(select(TopicProgress).where(TopicProgress.user_id == user_id, TopicProgress.exam_id == exam_id))
    return {r.topic_name: r for r in rows}


def _set(db, user_id, exam_id, topic_name, rating=None, mastery=None):
    p = db.scalar(select(TopicProgress).where(TopicProgress.user_id == user_id, TopicProgress.exam_id == exam_id, TopicProgress.topic_name == topic_name))
    if not p:
        p = TopicProgress(user_id=user_id, exam_id=exam_id, topic_name=topic_name, mastery=0.0, attempts=0)
        db.add(p)
    if mastery is not None:
        p.mastery = mastery
    else:
        p.mastery = mastery_update(p.mastery, rating, p.attempts)
    p.attempts += 1
    p.updated_at = datetime.utcnow()
    return p


@router.get("/practice")
def practice(exam_id: int, n: int = 10, topic_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Weighted sample: high-score clusters and weak topics are picked more often."""
    exam = get_owned_exam(exam_id, user, db)
    topics = {t.id: t for t in db.scalars(select(Topic).where(Topic.exam_id == exam.id))}
    prog = _progress(db, user.id, exam.id)
    stmt = select(Cluster).where(Cluster.exam_id == exam.id)
    if topic_id:
        stmt = stmt.where(Cluster.topic_id == topic_id)
    clusters = list(db.scalars(stmt))
    if not clusters:
        return []
    weights = []
    for c in clusters:
        t = topics.get(c.topic_id)
        mastery = prog[t.name].mastery if t and t.name in prog else 0
        weights.append(0.05 + c.score * (1.2 - mastery))
    picked, pool, w = [], clusters[:], weights[:]
    for _ in range(min(n, len(pool))):
        i = random.choices(range(len(pool)), weights=w, k=1)[0]
        picked.append(pool.pop(i))
        w.pop(i)
    out = []
    for c in picked:
        q = c.questions[0] if c.questions else None
        t = topics.get(c.topic_id)
        out.append({"question_id": q.id if q else None, "cluster_id": c.id, "text": c.representative, "marks": c.common_marks,
                    "topic": t.name if t else None, "band": c.band, "years": c.years})
    return out


@router.post("/practice")
def submit(exam_id: int, body: PracticeSubmit, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    for r in body.ratings:
        q = db.get(Question, r.question_id)
        if not q or q.exam_id != exam.id or not q.topic_id:
            continue
        t = db.get(Topic, q.topic_id)
        _set(db, user.id, exam.id, t.name, rating=r.rating)
    db.commit()
    return {"ok": True, "mastery": {k: v.mastery for k, v in _progress(db, user.id, exam.id).items()}}


@router.post("/mastery")
def set_mastery(exam_id: int, body: MasteryIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    _set(db, user.id, exam.id, body.topic_name, mastery=body.mastery)
    db.commit()
    return {"ok": True}


@router.get("/recommendations")
def recommendations(exam_id: int, hours_per_day: float = 3.0, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    prog = _progress(db, user.id, exam.id)
    topics = list(db.scalars(select(Topic).where(Topic.exam_id == exam.id)))
    rows = [{"id": t.id, "name": t.name, "unit": t.unit, "score": t.score, "band": t.band,
             "mastery": prog[t.name].mastery if t.name in prog else 0.0, "attempts": prog[t.name].attempts if t.name in prog else 0,
             "avg_marks": (t.stats or {}).get("avg_marks"), "question_count": (t.stats or {}).get("question_count", 0)} for t in topics]
    plan = build_plan(rows, exam.exam_date, max(0.5, min(hours_per_day, 16)))
    plan["weak_topics"] = [r for r in plan["ranked_topics"] if r["attempts"] > 0 and r["mastery"] < 0.5]
    return plan
