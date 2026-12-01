import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Document, User
from ..schemas import DocumentPatch
from ..security import get_current_user, get_owned_exam
from ..serializers import document_out
from ..services.pipeline import extract_document

router = APIRouter(prefix="/api", tags=["documents"])
ALLOWED = {".pdf", ".png", ".jpg", ".jpeg", ".txt", ".md", ".tif", ".tiff"}
DOC_TYPES = {"question_paper", "notes", "textbook", "syllabus", "web_material"}
MAX_FILE_MB = 60


def _owned_doc(doc_id: int, user: User, db: Session) -> Document:
    d = db.get(Document, doc_id)
    if not d:
        raise HTTPException(404, "Document not found")
    get_owned_exam(d.exam_id, user, db)
    return d


@router.post("/exams/{exam_id}/documents")
def upload(
    exam_id: int,
    files: list[UploadFile] = File(...),
    doc_type: str = Form("question_paper"),
    year: int | None = Form(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    exam = get_owned_exam(exam_id, user, db)
    if doc_type not in DOC_TYPES:
        raise HTTPException(400, f"doc_type must be one of {sorted(DOC_TYPES)}")
    folder = settings.UPLOAD_DIR / str(exam.id)
    folder.mkdir(parents=True, exist_ok=True)
    created = []
    for f in files:
        ext = Path(f.filename or "").suffix.lower()
        if ext not in ALLOWED:
            raise HTTPException(400, f"{f.filename}: unsupported file type")
        data = f.file.read()
        if len(data) > MAX_FILE_MB * 1024 * 1024:
            raise HTTPException(400, f"{f.filename}: larger than {MAX_FILE_MB} MB")
        safe = re.sub(r"[^\w.\- ]", "_", f.filename or "file")
        path = folder / f"{uuid.uuid4().hex[:8]}_{safe}"
        path.write_bytes(data)
        d = Document(exam_id=exam.id, filename=f.filename, stored_path=str(path), doc_type=doc_type,
                     year=year if len(files) == 1 else None, size_bytes=len(data))
        db.add(d)
        db.commit()
        extract_document(db, d)  # immediate extraction so the student can preview
        created.append(document_out(d))
    if exam.analysis_status == "done":
        exam.analysis_status = "stale"
        db.commit()
    return created


@router.get("/exams/{exam_id}/documents")
def list_docs(exam_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exam = get_owned_exam(exam_id, user, db)
    return [document_out(d) for d in sorted(exam.documents, key=lambda d: (d.doc_type, d.year or 0, d.filename))]


@router.get("/documents/{doc_id}")
def get_doc(doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return document_out(_owned_doc(doc_id, user, db), preview=True)


@router.get("/documents/{doc_id}/file")
def get_file(doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _owned_doc(doc_id, user, db)
    return FileResponse(d.stored_path, filename=d.filename)


@router.patch("/documents/{doc_id}")
def patch_doc(doc_id: int, body: DocumentPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _owned_doc(doc_id, user, db)
    data = body.model_dump(exclude_unset=True)
    if "doc_type" in data and data["doc_type"] not in DOC_TYPES:
        raise HTTPException(400, "invalid doc_type")
    for k, v in data.items():
        setattr(d, k, v)
    db.commit()
    return document_out(d)


@router.post("/documents/{doc_id}/reextract")
def reextract(doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _owned_doc(doc_id, user, db)
    d.status = "uploaded"
    return document_out(extract_document(db, d), preview=True)


@router.delete("/documents/{doc_id}")
def delete_doc(doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _owned_doc(doc_id, user, db)
    for q in list(d.exam.questions):
        if q.document_id == d.id:
            db.delete(q)
    Path(d.stored_path).unlink(missing_ok=True)
    db.delete(d)
    db.commit()
    return {"ok": True}
