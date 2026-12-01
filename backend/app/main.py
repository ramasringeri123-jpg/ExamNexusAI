import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import Base, engine
from .routers import analysis, auth, documents, exams, qa, reports, research, study
from .services import llm

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

Base.metadata.create_all(bind=engine)

app = FastAPI(title="ExamNexus AI", version="1.0.0", description="Intelligent exam preparation platform")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_ORIGIN, "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth, exams, documents, analysis, qa, research, study, reports):
    app.include_router(r.router)


@app.get("/api/health")
def health():
    from .services.extraction import _ocr_available

    try:
        import sentence_transformers  # noqa: F401
        emb = "sentence-transformers"
    except Exception:
        emb = "tfidf-fallback"
    return {"ok": True, "llm": llm.describe(), "embeddings": emb, "ocr": _ocr_available(),
            "search_provider": settings.SEARCH_PROVIDER, "database": settings.DATABASE_URL.split(":")[0]}
