from collections import Counter, defaultdict

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Cluster, Question, Topic, User
from ..schemas import TopicAssign, TopicIn
from ..security import get_current_user, get_owned_exam
from ..serializers import cluster_out, question_out, topic_out
from ..services import pipeline

router = APIRouter(prefix="/api/exams/{exam_id}", tags=["analysis"])


def _topic_names(db, exam_id) -> dict[int, str]:
    return {t.id: t.name for t in db.scalars(select(Topic).where(Topic.exam_id == exam_id))}


@router.get("/overview")
def overview(exam_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    qs = list(db.scalars(select(Question).where(Question.exam_id == exam.id)))
    clusters = list(db.scalars(select(Cluster).where(Cluster.exam_id == exam.id).order_by(Cluster.score.desc())))
    topics = list(db.scalars(select(Topic).where(Topic.exam_id == exam.id).order_by(Topic.score.desc())))
    names = {t.id: t.name for t in topics}
    per_year = Counter(q.year for q in qs if q.year)
    return {
        "totals": {"questions": len(qs), "clusters": len(clusters), "repeated": sum(1 for c in clusters if c.count > 1),
                   "topics": len(topics), "years": sorted(per_year), "papers": sum(1 for d in exam.documents if d.doc_type == "question_paper")},
        "questions_per_year": [{"year": y, "count": per_year[y]} for y in sorted(per_year)],
        "band_counts": dict(Counter(c.band for c in clusters)),
        "top_clusters": [cluster_out(c, names) for c in clusters[:8]],
        "top_topics": [topic_out(t) for t in topics[:8]],
    }


# ------------------------------------------------------------ repeated questions
@router.get("/clusters")
def clusters(
    exam_id: int,
    min_count: int = 1,
    topic_id: int | None = None,
    band: str | None = None,
    sort: str = Query("score", pattern="^(score|count|recent|marks)$"),
    q: str = "",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    exam = get_owned_exam(exam_id, user, db)
    stmt = select(Cluster).where(Cluster.exam_id == exam.id, Cluster.count >= min_count)
    if topic_id:
        stmt = stmt.where(Cluster.topic_id == topic_id)
    if band:
        stmt = stmt.where(Cluster.band == band)
    rows = list(db.scalars(stmt))
    if q:
        rows = [c for c in rows if q.lower() in c.representative.lower()]
    key = {"score": lambda c: -c.score, "count": lambda c: (-c.count, -c.score),
           "recent": lambda c: -(max(c.years) if c.years else 0), "marks": lambda c: -(c.avg_marks or 0)}[sort]
    rows.sort(key=key)
    names = _topic_names(db, exam.id)
    return [cluster_out(c, names, with_questions=True) for c in rows]


@router.patch("/clusters/{cluster_id}/topic")
def set_cluster_topic(exam_id: int, cluster_id: int, body: TopicAssign, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    c = db.get(Cluster, cluster_id)
    t = db.get(Topic, body.topic_id)
    if not c or c.exam_id != exam.id or not t or t.exam_id != exam.id:
        raise HTTPException(404, "Not found")
    c.topic_id = t.id
    for qq in c.questions:
        qq.topic_id, qq.topic_manual = t.id, True
    db.commit()
    pipeline.stage_score(db, exam)
    return cluster_out(c, _topic_names(db, exam.id))


@router.patch("/questions/{question_id}/topic")
def set_question_topic(exam_id: int, question_id: int, body: TopicAssign, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    qq = db.get(Question, question_id)
    t = db.get(Topic, body.topic_id)
    if not qq or qq.exam_id != exam.id or not t or t.exam_id != exam.id:
        raise HTTPException(404, "Not found")
    qq.topic_id, qq.topic_manual = t.id, True
    db.commit()
    pipeline.assign_cluster_topics(db, exam)
    pipeline.stage_score(db, exam)
    return question_out(qq)


# ------------------------------------------------------------ topics
@router.get("/topics")
def topics(exam_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    ts = list(db.scalars(select(Topic).where(Topic.exam_id == exam.id).order_by(Topic.score.desc())))
    qs = list(db.scalars(select(Question).where(Question.exam_id == exam.id)))
    by_topic = defaultdict(list)
    for qq in qs:
        by_topic[qq.topic_id].append(question_out(qq))
    units = defaultdict(list)
    for t in ts:
        units[t.unit or "General"].append(t.id)
    return {"topics": [{**topic_out(t), "questions": by_topic.get(t.id, [])} for t in ts],
            "units": [{"unit": u, "topic_ids": ids} for u, ids in units.items()],
            "unassigned": by_topic.get(None, [])}


@router.post("/topics")
def add_topic(exam_id: int, body: TopicIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    t = Topic(exam_id=exam.id, name=body.name.strip(), unit=body.unit.strip(), manual=True)
    db.add(t)
    db.commit()
    return topic_out(t)


@router.patch("/topics/{topic_id}")
def rename_topic(exam_id: int, topic_id: int, body: TopicIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    t = db.get(Topic, topic_id)
    if not t or t.exam_id != exam.id:
        raise HTTPException(404, "Topic not found")
    t.name, t.unit, t.manual = body.name.strip(), body.unit.strip(), True
    db.commit()
    return topic_out(t)


# ------------------------------------------------------------ marks
@router.get("/marks")
def marks(exam_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    qs = list(db.scalars(select(Question).where(Question.exam_id == exam.id)))
    clusters = list(db.scalars(select(Cluster).where(Cluster.exam_id == exam.id).order_by(Cluster.score.desc())))
    topics = list(db.scalars(select(Topic).where(Topic.exam_id == exam.id).order_by(Topic.score.desc())))
    names = {t.id: t.name for t in topics}

    dist = Counter(str(q.marks) if q.marks else "unknown" for q in qs)
    categories = [str(m) for m in settings.MARK_CATEGORIES]
    extra = sorted({k for k in dist if k not in categories and k != "unknown"}, key=int)
    ordered = categories + extra + (["unknown"] if "unknown" in dist else [])

    matrix = []
    for t in topics:
        row = {"topic": t.name}
        for k in ordered:
            row[k] = sum(1 for q in qs if q.topic_id == t.id and (str(q.marks) if q.marks else "unknown") == k)
        row["avg_marks"] = (t.stats or {}).get("avg_marks")
        row["total_marks"] = (t.stats or {}).get("total_marks", 0)
        matrix.append(row)

    by_year = defaultdict(Counter)
    for q in qs:
        if q.year:
            by_year[q.year][str(q.marks) if q.marks else "unknown"] += 1

    return {
        "categories": ordered,
        "distribution": [{"marks": k, "count": dist.get(k, 0)} for k in ordered],
        "topic_matrix": matrix,
        "by_year": [{"year": y, **dict(c)} for y, c in sorted(by_year.items())],
        "long_answer": [cluster_out(c, names) for c in clusters if (c.common_marks or 0) >= 10][:20],
        "medium_answer": [cluster_out(c, names) for c in clusters if 5 < (c.common_marks or 0) < 10][:20],
        "short_answer": [cluster_out(c, names) for c in clusters if 0 < (c.common_marks or 0) <= 5][:20],
    }


# ------------------------------------------------------------ probability
@router.get("/probability")
def probability(exam_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    topics = list(db.scalars(select(Topic).where(Topic.exam_id == exam.id).order_by(Topic.score.desc())))
    clusters = list(db.scalars(select(Cluster).where(Cluster.exam_id == exam.id).order_by(Cluster.score.desc())))
    names = {t.id: t.name for t in topics}
    qs = list(db.scalars(select(Question).where(Question.exam_id == exam.id)))
    years = sorted({q.year for q in qs if q.year})
    trend = []
    for y in years:
        row = {"year": y}
        for t in topics[:6]:
            row[t.name] = sum(1 for q in qs if q.year == y and q.topic_id == t.id)
        trend.append(row)
    return {
        "disclaimer": "Estimated appearance scores are based only on historical patterns in the papers you uploaded "
                      "(frequency, recency, repetition interval, topic recurrence and marks). They are not guarantees.",
        "years_analyzed": years,
        "target_year": (topics[0].stats or {}).get("target_year") if topics else None,
        "topics": [topic_out(t) for t in topics],
        "questions": {b: [cluster_out(c, names) for c in clusters if c.band == b][:40] for b in ("high", "medium", "low")},
        "topic_trend": trend,
        "trend_topics": [t.name for t in topics[:6]],
    }
