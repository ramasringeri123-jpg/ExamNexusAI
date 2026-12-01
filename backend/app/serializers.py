from .models import Cluster, Document, Exam, Question, ResearchResult, Topic


def exam_out(e: Exam, counts: dict | None = None) -> dict:
    d = {
        "id": e.id, "name": e.name, "exam_type": e.exam_type, "university": e.university, "subject": e.subject,
        "course_code": e.course_code, "exam_date": e.exam_date, "target_year": e.target_year,
        "syllabus_text": e.syllabus_text, "notes": e.notes,
        "analysis_status": e.analysis_status, "analysis_stage": e.analysis_stage, "analysis_progress": e.analysis_progress,
        "analysis_error": e.analysis_error, "analyzed_at": e.analyzed_at.isoformat() if e.analyzed_at else None,
        "created_at": e.created_at.isoformat(),
    }
    if counts is not None:
        d["counts"] = counts
    return d


def document_out(d: Document, preview: bool = False) -> dict:
    out = {
        "id": d.id, "filename": d.filename, "doc_type": d.doc_type, "year": d.year, "session": d.session,
        "status": d.status, "page_count": d.page_count, "ocr_used": d.ocr_used, "error": d.error,
        "size_bytes": d.size_bytes, "source_url": d.source_url, "created_at": d.created_at.isoformat(),
        "char_count": len(d.text or ""),
    }
    if preview:
        out["preview"] = (d.text or "")[:6000]
    return out


def question_out(q: Question) -> dict:
    return {"id": q.id, "label": q.label, "text": q.text, "marks": q.marks, "year": q.year, "section": q.section,
            "document_id": q.document_id, "cluster_id": q.cluster_id, "topic_id": q.topic_id, "topic_manual": q.topic_manual}


def cluster_out(c: Cluster, topic_names: dict[int, str] | None = None, with_questions: bool = False) -> dict:
    d = {"id": c.id, "representative": c.representative, "count": c.count, "years": c.years, "avg_marks": c.avg_marks,
         "common_marks": c.common_marks, "has_exact_repeat": c.has_exact_repeat, "topic_id": c.topic_id,
         "topic_name": (topic_names or {}).get(c.topic_id), "score": c.score, "band": c.band, "score_breakdown": c.score_breakdown,
         "variation_count": len({q.normalized for q in c.questions}) if with_questions else None}
    if with_questions:
        d["questions"] = [question_out(q) for q in sorted(c.questions, key=lambda q: (q.year or 0))]
    return d


def topic_out(t: Topic) -> dict:
    return {"id": t.id, "name": t.name, "unit": t.unit, "keywords": t.keywords, "from_syllabus": t.from_syllabus,
            "manual": t.manual, "score": t.score, "band": t.band, "stats": t.stats}


def research_out(r: ResearchResult) -> dict:
    return {"id": r.id, "status": r.status, "queries": r.queries, "sources": r.sources, "summary": r.summary,
            "important_topics": r.important_topics, "important_questions": r.important_questions, "materials": r.materials,
            "downloaded_document_ids": r.downloaded_document_ids, "error": r.error, "created_at": r.created_at.isoformat()}
