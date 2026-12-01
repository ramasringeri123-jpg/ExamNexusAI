from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    exams = relationship("Exam", back_populates="user", cascade="all, delete-orphan")


class Exam(Base):
    """A preparation workspace: one exam / subject (e.g. 'TOC – Semester 5' or 'GATE CSE')."""
    __tablename__ = "exams"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    exam_type: Mapped[str] = mapped_column(String(50), default="university")  # university | competitive | school | certification | other
    university: Mapped[str] = mapped_column(String(200), default="")
    subject: Mapped[str] = mapped_column(String(200), default="")
    course_code: Mapped[str] = mapped_column(String(50), default="")
    exam_date: Mapped[str] = mapped_column(String(20), default="")  # ISO date
    target_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    syllabus_text: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")

    analysis_status: Mapped[str] = mapped_column(String(30), default="idle")  # idle | running | done | failed
    analysis_stage: Mapped[str] = mapped_column(String(120), default="")
    analysis_progress: Mapped[int] = mapped_column(Integer, default=0)
    analysis_error: Mapped[str] = mapped_column(Text, default="")
    analyzed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="exams")
    documents = relationship("Document", back_populates="exam", cascade="all, delete-orphan")
    questions = relationship("Question", back_populates="exam", cascade="all, delete-orphan")
    clusters = relationship("Cluster", back_populates="exam", cascade="all, delete-orphan")
    topics = relationship("Topic", back_populates="exam", cascade="all, delete-orphan")
    research = relationship("ResearchResult", back_populates="exam", cascade="all, delete-orphan")
    answers = relationship("AnswerCache", back_populates="exam", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"), index=True)
    filename: Mapped[str] = mapped_column(String(300))
    stored_path: Mapped[str] = mapped_column(String(500))
    doc_type: Mapped[str] = mapped_column(String(30), default="question_paper")  # question_paper | notes | textbook | syllabus | web_material
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    session: Mapped[str] = mapped_column(String(50), default="")  # e.g. "May/June"
    source_url: Mapped[str] = mapped_column(String(800), default="")
    status: Mapped[str] = mapped_column(String(30), default="uploaded")  # uploaded | extracted | failed
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    ocr_used: Mapped[bool] = mapped_column(Boolean, default=False)
    text: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str] = mapped_column(Text, default="")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    exam = relationship("Exam", back_populates="documents")


class Topic(Base):
    __tablename__ = "topics"
    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"), index=True)
    name: Mapped[str] = mapped_column(String(250))
    unit: Mapped[str] = mapped_column(String(120), default="")
    keywords: Mapped[list] = mapped_column(JSON, default=list)
    from_syllabus: Mapped[bool] = mapped_column(Boolean, default=False)
    manual: Mapped[bool] = mapped_column(Boolean, default=False)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    band: Mapped[str] = mapped_column(String(10), default="low")
    stats: Mapped[dict] = mapped_column(JSON, default=dict)

    exam = relationship("Exam", back_populates="topics")


class Cluster(Base):
    """A group of repeated / semantically similar questions."""
    __tablename__ = "clusters"
    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"), index=True)
    representative: Mapped[str] = mapped_column(Text)
    count: Mapped[int] = mapped_column(Integer, default=1)
    years: Mapped[list] = mapped_column(JSON, default=list)
    avg_marks: Mapped[float | None] = mapped_column(Float, nullable=True)
    common_marks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    has_exact_repeat: Mapped[bool] = mapped_column(Boolean, default=False)
    topic_id: Mapped[int | None] = mapped_column(ForeignKey("topics.id"), nullable=True)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    band: Mapped[str] = mapped_column(String(10), default="low")
    score_breakdown: Mapped[dict] = mapped_column(JSON, default=dict)

    exam = relationship("Exam", back_populates="clusters")
    questions = relationship("Question", back_populates="cluster")


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"), index=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    label: Mapped[str] = mapped_column(String(30), default="")
    text: Mapped[str] = mapped_column(Text)
    normalized: Mapped[str] = mapped_column(Text, default="")
    marks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    section: Mapped[str] = mapped_column(String(50), default="")
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("clusters.id"), nullable=True)
    topic_id: Mapped[int | None] = mapped_column(ForeignKey("topics.id"), nullable=True)
    topic_manual: Mapped[bool] = mapped_column(Boolean, default=False)

    exam = relationship("Exam", back_populates="questions")
    cluster = relationship("Cluster", back_populates="questions")


class TopicProgress(Base):
    __tablename__ = "topic_progress"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"), index=True)
    topic_name: Mapped[str] = mapped_column(String(250))  # name-keyed so it survives re-analysis
    mastery: Mapped[float] = mapped_column(Float, default=0.0)  # 0..1
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ResearchResult(Base):
    __tablename__ = "research_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="running")
    queries: Mapped[list] = mapped_column(JSON, default=list)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    summary: Mapped[str] = mapped_column(Text, default="")
    important_topics: Mapped[list] = mapped_column(JSON, default=list)
    important_questions: Mapped[list] = mapped_column(JSON, default=list)
    materials: Mapped[list] = mapped_column(JSON, default=list)
    downloaded_document_ids: Mapped[list] = mapped_column(JSON, default=list)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    exam = relationship("Exam", back_populates="research")


class AnswerCache(Base):
    __tablename__ = "answer_cache"
    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"), index=True)
    question_key: Mapped[str] = mapped_column(String(64), index=True)
    question: Mapped[str] = mapped_column(Text)
    marks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    answer: Mapped[str] = mapped_column(Text)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    generated_by: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    exam = relationship("Exam", back_populates="answers")
