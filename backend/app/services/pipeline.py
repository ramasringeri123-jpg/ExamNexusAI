"""Orchestrates the full AI pipeline for one exam workspace.

Each stage is a separate function that reads from / writes to the database, so stages
can be run independently (e.g. re-run only topic classification after the syllabus changes).

  extract_documents → extract_questions → cluster → classify_topics → score → build_rag_index
"""
from __future__ import annotations

import logging
import traceback
from collections import defaultdict
from datetime import date, datetime

import numpy as np
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import Cluster, Document, Exam, Question, Topic
from . import embeddings, probability, rag
from .clustering import cluster_questions, most_common
from .extraction import extract_any
from .question_extractor import detect_year, extract_questions
from .topics import TopicDef, classify_to_syllabus, discover_topics, parse_syllabus

log = logging.getLogger(__name__)
MIN_SYLLABUS_SIMILARITY = 0.20


def _progress(db: Session, exam: Exam, stage: str, pct: int):
    exam.analysis_stage = stage
    exam.analysis_progress = pct
    db.commit()


# ---------------------------------------------------------------- stage 1-2
def extract_document(db: Session, doc: Document) -> Document:
    try:
        res = extract_any(doc.stored_path)
        doc.text = res.text
        doc.page_count = res.page_count
        doc.ocr_used = res.ocr_used
        doc.status = "extracted" if res.text.strip() else "failed"
        doc.error = "; ".join(res.warnings or []) or ("" if res.text.strip() else "No text could be extracted.")
        if doc.doc_type == "question_paper" and not doc.year:
            doc.year = detect_year(res.text, doc.filename)
    except Exception as e:
        doc.status = "failed"
        doc.error = str(e)
    db.commit()
    return doc


def extract_documents(db: Session, exam: Exam):
    for doc in exam.documents:
        if doc.status != "extracted":
            extract_document(db, doc)


# ---------------------------------------------------------------- stage 3-4
def stage_extract_questions(db: Session, exam: Exam) -> list[Question]:
    manual = {q.normalized: q.topic_id for q in exam.questions if q.topic_manual}
    db.execute(delete(Question).where(Question.exam_id == exam.id))
    db.execute(delete(Cluster).where(Cluster.exam_id == exam.id))
    db.commit()
    papers = [d for d in exam.documents if d.doc_type == "question_paper" and d.status == "extracted"]
    out: list[Question] = []
    for d in papers:
        for rq in extract_questions(d.text, year=d.year, filename=d.filename):
            q = Question(exam_id=exam.id, document_id=d.id, label=rq.label, text=rq.text, normalized=rq.normalized,
                         marks=rq.marks, year=rq.year or d.year, section=rq.section)
            if rq.normalized in manual:
                q._manual_topic = manual[rq.normalized]  # restored after topics are rebuilt
            db.add(q)
            out.append(q)
    db.commit()
    return out


# ---------------------------------------------------------------- stage 5-6
def stage_cluster(db: Session, exam: Exam, questions: list[Question]) -> tuple[list[Cluster], np.ndarray]:
    if not questions:
        return [], np.zeros((0, 1))
    vecs = embeddings.embed([q.text for q in questions])
    results = cluster_questions([q.normalized for q in questions], vecs)
    clusters: list[Cluster] = []
    for r in results:
        members = [questions[i] for i in r.member_indices]
        marks = [m.marks for m in members if m.marks]
        c = Cluster(
            exam_id=exam.id,
            representative=questions[r.representative_index].text,
            count=len(members),
            years=sorted({m.year for m in members if m.year}),
            avg_marks=round(sum(marks) / len(marks), 2) if marks else None,
            common_marks=most_common(marks),
            has_exact_repeat=r.has_exact_repeat,
        )
        db.add(c)
        db.flush()
        for m in members:
            m.cluster_id = c.id
        clusters.append(c)
    db.commit()
    return clusters, vecs


# ---------------------------------------------------------------- stage 7
def stage_topics(db: Session, exam: Exam, questions: list[Question], vecs: np.ndarray):
    # keep manually created topics, rebuild automatic ones
    manual_topics = {t.id: t for t in exam.topics if t.manual}
    for t in list(exam.topics):
        if not t.manual:
            db.delete(t)
    db.commit()
    if not questions:
        return

    defs: list[TopicDef] = parse_syllabus(exam.syllabus_text) if exam.syllabus_text.strip() else []
    if defs:
        idx, sims = classify_to_syllabus([q.text for q in questions], defs)
        used = sorted(set(i for i, s in zip(idx, sims) if s >= MIN_SYLLABUS_SIMILARITY))
        topic_rows = {}
        for i in used:
            t = Topic(exam_id=exam.id, name=defs[i].name, unit=defs[i].unit, from_syllabus=True)
            db.add(t)
            topic_rows[i] = t
        other = None
        db.flush()
        for q, i, s in zip(questions, idx, sims):
            if s >= MIN_SYLLABUS_SIMILARITY:
                q.topic_id = topic_rows[i].id
            else:
                if other is None:
                    other = Topic(exam_id=exam.id, name="Other / Unmapped", unit="")
                    db.add(other)
                    db.flush()
                q.topic_id = other.id
    else:
        tdefs, labels = discover_topics([q.text for q in questions], vecs)
        rows = []
        for td in tdefs:
            t = Topic(exam_id=exam.id, name=td.name, keywords=td.keywords)
            db.add(t)
            rows.append(t)
        db.flush()
        for q, lab in zip(questions, labels):
            q.topic_id = rows[lab].id

    # restore manual corrections
    for q in questions:
        mt = getattr(q, "_manual_topic", None)
        if mt and (mt in manual_topics or db.get(Topic, mt)):
            q.topic_id = mt
            q.topic_manual = True
    db.commit()
    assign_cluster_topics(db, exam)


def assign_cluster_topics(db: Session, exam: Exam):
    for c in db.scalars(select(Cluster).where(Cluster.exam_id == exam.id)):
        tid = most_common([q.topic_id for q in c.questions])
        c.topic_id = tid
    db.commit()


# ---------------------------------------------------------------- stage 8-10
def target_year_for(exam: Exam, all_years: list[int]) -> int:
    if exam.target_year:
        return exam.target_year
    if exam.exam_date:
        try:
            return date.fromisoformat(exam.exam_date).year
        except ValueError:
            pass
    return (max(all_years) + 1) if all_years else date.today().year


def stage_score(db: Session, exam: Exam):
    questions = list(db.scalars(select(Question).where(Question.exam_id == exam.id)))
    clusters = list(db.scalars(select(Cluster).where(Cluster.exam_id == exam.id)))
    topics = list(db.scalars(select(Topic).where(Topic.exam_id == exam.id)))
    all_years = sorted({q.year for q in questions if q.year})
    target = target_year_for(exam, all_years)
    max_marks = max([q.marks for q in questions if q.marks] or [10])

    topic_years: dict[int, set] = defaultdict(set)
    topic_q: dict[int, list[Question]] = defaultdict(list)
    for q in questions:
        if q.topic_id:
            topic_q[q.topic_id].append(q)
            if q.year:
                topic_years[q.topic_id].add(q.year)
    n_years = len(all_years) or 1

    cluster_scores_by_topic: dict[int, list[float]] = defaultdict(list)
    for c in clusters:
        share = len(topic_years.get(c.topic_id, ())) / n_years if c.topic_id else 0
        s, parts = probability.score_cluster(c.years, all_years, target, share, c.avg_marks, max_marks)
        c.score, c.band, c.score_breakdown = s, probability.band(s), parts
        if c.topic_id:
            cluster_scores_by_topic[c.topic_id].append(s)

    for t in topics:
        qs = topic_q.get(t.id, [])
        s, stats = probability.score_topic([q.year for q in qs], all_years, cluster_scores_by_topic.get(t.id, []), len(qs), len(questions))
        marks = [q.marks for q in qs if q.marks]
        dist: dict[str, int] = defaultdict(int)
        for m in marks:
            dist[str(m)] += 1
        stats.update({"question_count": len(qs), "avg_marks": round(sum(marks) / len(marks), 2) if marks else None,
                      "total_marks": sum(marks), "marks_distribution": dict(dist), "target_year": target})
        t.score, t.band, t.stats = s, probability.band(s), stats
    db.commit()


# ---------------------------------------------------------------- stage 11
def stage_index(db: Session, exam: Exam) -> int:
    docs = [d for d in exam.documents if d.status == "extracted"]
    return rag.build_index(exam.id, docs)


# ---------------------------------------------------------------- runner
def run_full_pipeline(exam_id: int):
    db = SessionLocal()
    exam = db.get(Exam, exam_id)
    if not exam:
        return
    try:
        exam.analysis_status, exam.analysis_error = "running", ""
        _progress(db, exam, "Extracting text (OCR for scanned pages)…", 5)
        extract_documents(db, exam)
        db.refresh(exam)
        _progress(db, exam, "Extracting & normalising questions…", 25)
        questions = stage_extract_questions(db, exam)
        _progress(db, exam, f"Detecting repeated / similar questions ({len(questions)} found)…", 40)
        clusters, vecs = stage_cluster(db, exam, questions)
        _progress(db, exam, "Classifying topics…", 60)
        db.refresh(exam)
        stage_topics(db, exam, questions, vecs)
        _progress(db, exam, "Analysing marks, frequency & trends…", 75)
        stage_score(db, exam)
        _progress(db, exam, "Building semantic search index (RAG)…", 88)
        db.refresh(exam)
        stage_index(db, exam)
        exam.analysis_status = "done"
        exam.analyzed_at = datetime.utcnow()
        _progress(db, exam, "Analysis complete", 100)
    except Exception as e:
        log.error("Pipeline failed: %s", traceback.format_exc())
        db.rollback()
        exam = db.get(Exam, exam_id)
        exam.analysis_status = "failed"
        exam.analysis_error = str(e)
        db.commit()
    finally:
        db.close()
