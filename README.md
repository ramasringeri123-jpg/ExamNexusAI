# ExamNexus AI – Intelligent Exam Preparation Platform

Upload 5–20 previous-year question papers plus notes/textbooks (or let the app research the exam online), and ExamNexus AI will:

- extract every question (OCR for scanned PDFs),
- find **exact and semantically similar repeated questions** and show the years they appeared,
- classify questions into **topics / syllabus units** (with manual correction),
- analyse **marks distribution** (2 / 5 / 7 / 8 / 10 / 15 / 20 marks),
- score topics and questions by **historical frequency, recency, repetition interval and marks** (High / Medium / Low),
- write **mark-based answers grounded in your own material** (RAG with FAISS + Sentence-Transformers),
- **research the exam on the internet** (papers, syllabus, important questions, notes — PDFs are downloaded and analysed too),
- build a **personalised study plan** from your weak topics,
- export everything as a **PDF study pack**.

> ⚠️ Probability scores are *historical estimates* computed only from the uploaded papers. They are not guarantees.

---

## Tech stack

| Layer | Tech |
|---|---|
| Frontend | React 18, Vite, Tailwind CSS, Recharts, React Router |
| Backend | Python, FastAPI, SQLAlchemy (SQLite → PostgreSQL) , JWT auth |
| Documents | PyMuPDF, pdfplumber, Tesseract OCR |
| AI / ML | Sentence-Transformers (`all-MiniLM-L6-v2`), scikit-learn (agglomerative clustering, K-Means, TF-IDF) |
| RAG | LangChain text splitters + FAISS, bring-your-own LLM |
| LLM | **Any OpenAI-compatible API** (OpenAI, Groq, OpenRouter, Together, DeepSeek, Ollama, LM Studio) **or Google Gemini** |
| Research | DuckDuckGo (no key) / Tavily / Serper, BeautifulSoup |
| PDF export | ReportLab |

---

## 1. Prerequisites (Windows)

1. **Python 3.10 – 3.12** – https://www.python.org/downloads/ (tick *Add Python to PATH*)
2. **Node.js 18+** – https://nodejs.org/
3. **Tesseract OCR** (only needed for scanned PDFs) – https://github.com/UB-Mannheim/tesseract/wiki
   Default install path `C:\Program Files\Tesseract-OCR\tesseract.exe` is already set in `.env.example`.

## 2. Setup (one time)

Double-click **`setup.bat`**, or run manually:

```bat
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env

cd ..\frontend
npm install
```

> The first `pip install` downloads PyTorch (needed by Sentence-Transformers) — about 1–2 GB. If it isn't installed the app still runs, using a TF-IDF fallback for similarity.

## 3. Add your LLM key

Open `backend/.env` and fill in **your own** provider:

```env
# OpenAI
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=sk-...

# Groq (free tier)
# LLM_BASE_URL=https://api.groq.com/openai/v1
# LLM_MODEL=llama-3.3-70b-versatile

# Gemini
# LLM_PROVIDER=gemini
# LLM_MODEL=gemini-2.0-flash

# Fully offline with Ollama:  ollama pull llama3.1
# LLM_BASE_URL=http://localhost:11434/v1
# LLM_MODEL=llama3.1
# LLM_API_KEY=ollama
```

With no key (`LLM_PROVIDER=none`), everything except AI-written answers/summaries still works (answers become extractive).

## 4. Run

Double-click **`start.bat`** (opens backend + frontend), or in two terminals:

```bat
cd backend && .venv\Scripts\activate && uvicorn app.main:app --reload --port 8000
cd frontend && npm run dev
```

Open **http://localhost:5173** → register → create an exam → upload papers → **Run AI analysis**.
API docs: http://localhost:8000/docs

---

## AI pipeline

```
PDF uploads → text extraction (PyMuPDF → pdfplumber → Tesseract OCR)
→ question extraction (sections, numbering, sub-parts, marks, year)
→ cleaning & normalisation
→ embeddings (Sentence-Transformers) → exact-repeat merge + agglomerative clustering (cosine ≥ 0.78)
→ topic classification (syllabus-mapped, or K-Means + TF-IDF labels)
→ marks analysis → historical frequency / recency / interval / topic-recurrence scoring
→ FAISS index of notes, textbooks & web material
→ grounded, mark-based answer generation (cites [S1], [S2]…)
→ personalised recommendations from practice ratings
```

Each stage is its own function in `backend/app/services/pipeline.py` and can be re-run independently.

### Scoring (per question group)

```
score = 0.35·frequency + 0.25·recency + 0.15·interval_due + 0.15·topic_strength + 0.10·marks_weight
High ≥ 0.55 · Medium ≥ 0.30 · Low < 0.30   (a question asked only once is capped below High)
```

## Project structure

```
ExamNexusAI/
├─ backend/
│  ├─ app/
│  │  ├─ main.py            FastAPI app
│  │  ├─ config.py          settings from .env
│  │  ├─ models.py          SQLAlchemy models
│  │  ├─ routers/           auth, exams, documents, analysis, qa (RAG), research, study, reports
│  │  └─ services/          extraction, question_extractor, embeddings, clustering, topics,
│  │                        probability, rag, llm, research, recommendations, pdf_report, pipeline
│  ├─ requirements.txt
│  └─ .env.example
├─ frontend/
│  └─ src/pages/…           Login, Exams, Overview, Documents, Repeated, Topics, Marks,
│                           Probability, Ask AI, Web Research, Study Plan, Exam Details
├─ setup.bat
└─ start.bat
```

## Switching to PostgreSQL

```
pip install psycopg2-binary
DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/examnexus
```
Tables are created automatically on startup.

## Tips for best results

- Name papers with the year, e.g. `TOC_2021.pdf`, or set the year in the Documents table.
- Paste the syllabus (units) in **Exam Details** → topics map to your units.
- Upload notes/textbooks so answers are grounded in what your lecturer teaches.
