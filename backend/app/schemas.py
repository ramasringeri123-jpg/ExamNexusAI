from pydantic import BaseModel, EmailStr, Field


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class ExamIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    exam_type: str = "university"
    university: str = ""
    subject: str = ""
    course_code: str = ""
    exam_date: str = ""
    target_year: int | None = None
    syllabus_text: str = ""
    notes: str = ""


class ExamPatch(BaseModel):
    name: str | None = None
    exam_type: str | None = None
    university: str | None = None
    subject: str | None = None
    course_code: str | None = None
    exam_date: str | None = None
    target_year: int | None = None
    syllabus_text: str | None = None
    notes: str | None = None


class DocumentPatch(BaseModel):
    doc_type: str | None = None
    year: int | None = None
    session: str | None = None


class TopicIn(BaseModel):
    name: str
    unit: str = ""


class TopicAssign(BaseModel):
    topic_id: int


class AskIn(BaseModel):
    question: str = Field(min_length=3)
    marks: int | None = None
    use_cache: bool = True


class ResearchIn(BaseModel):
    extra_query: str = ""
    download_pdfs: bool | None = None


class PracticeRating(BaseModel):
    question_id: int
    rating: float = Field(ge=0, le=1)  # 0 = didn't know, 0.5 = partly, 1 = confident


class PracticeSubmit(BaseModel):
    ratings: list[PracticeRating]


class MasteryIn(BaseModel):
    topic_name: str
    mastery: float = Field(ge=0, le=1)


class ReportIn(BaseModel):
    include_answers: bool = False
    answer_count: int = Field(default=10, ge=0, le=40)
