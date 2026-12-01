import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { BrainCircuit, CalendarDays, FileText, LogOut, Plus, Repeat, Trash2, X } from "lucide-react";
import { api, errMsg } from "../api";
import { useAuth } from "../auth";
import { Alert, Badge, Empty, Spinner } from "../components/ui";
import ExamForm from "../components/ExamForm";

export default function Exams() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const [exams, setExams] = useState(null);
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [health, setHealth] = useState(null);

  const load = () => api.get("/exams").then((r) => setExams(r.data));
  useEffect(() => {
    load();
    api.get("/health").then((r) => setHealth(r.data)).catch(() => {});
  }, []);

  const create = async (body) => {
    setBusy(true);
    try {
      const r = await api.post("/exams", body);
      nav(`/exams/${r.data.id}/documents`);
    } catch (e) {
      setErr(errMsg(e));
    } finally {
      setBusy(false);
    }
  };

  const remove = async (id) => {
    if (!confirm("Delete this exam workspace and all its documents?")) return;
    await api.delete(`/exams/${id}`);
    load();
  };

  const daysLeft = (d) => (d ? Math.ceil((new Date(d) - new Date()) / 86400000) : null);

  return (
    <div className="min-h-screen">
      <header className="border-b bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2 text-lg font-bold text-brand-700"><BrainCircuit /> ExamNexus AI</div>
          <div className="flex items-center gap-3 text-sm text-slate-600">
            Hi, {user?.name}
            <button className="btn-ghost" onClick={logout}><LogOut className="h-4 w-4" /> Log out</button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl space-y-6 px-6 py-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div><h1 className="h-page">Your exams</h1><p className="sub">Create one workspace per exam or subject, then upload papers and materials.</p></div>
          <button className="btn-primary" onClick={() => setCreating(true)}><Plus className="h-4 w-4" /> New exam</button>
        </div>

        {health && !health.llm?.enabled && (
          <Alert kind="warn">
            No LLM API key is configured yet — analysis, repeated-question detection and PDFs all work, but answers will be extractive. Add your
            own key (OpenAI-compatible, Groq, Gemini or local Ollama) in <code>backend/.env</code> and restart the backend.
          </Alert>
        )}

        {creating && (
          <div className="card p-6">
            <div className="mb-4 flex items-center justify-between"><h2 className="font-semibold">New exam workspace</h2>
              <button className="btn-ghost" onClick={() => setCreating(false)}><X className="h-4 w-4" /></button></div>
            {err && <div className="mb-3"><Alert kind="error">{err}</Alert></div>}
            <ExamForm onSubmit={create} submitLabel="Create & upload papers" busy={busy} />
          </div>
        )}

        {exams === null ? <Spinner /> : exams.length === 0 && !creating ? (
          <Empty icon={FileText} title="No exams yet">Create your first exam workspace, upload 5–20 previous papers plus notes, and run the analysis.</Empty>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {exams.map((e) => {
              const dl = daysLeft(e.exam_date);
              return (
                <div key={e.id} className="card group flex flex-col p-5 transition hover:shadow-md">
                  <Link to={`/exams/${e.id}`} className="flex-1">
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="font-semibold text-slate-900 group-hover:text-brand-700">{e.name}</h3>
                      <Badge color={e.analysis_status === "done" ? "green" : e.analysis_status === "running" ? "amber" : "slate"}>{e.analysis_status}</Badge>
                    </div>
                    <p className="mt-1 text-sm text-slate-500">{[e.subject, e.university].filter(Boolean).join(" • ") || e.exam_type}</p>
                    <div className="mt-4 flex flex-wrap gap-3 text-xs text-slate-600">
                      <span className="flex items-center gap-1"><FileText className="h-3.5 w-3.5" /> {e.counts.question_papers} papers</span>
                      <span className="flex items-center gap-1"><Repeat className="h-3.5 w-3.5" /> {e.counts.repeated_clusters} repeated</span>
                      {dl !== null && <span className="flex items-center gap-1"><CalendarDays className="h-3.5 w-3.5" /> {dl >= 0 ? `${dl} days left` : "exam passed"}</span>}
                    </div>
                  </Link>
                  <button onClick={() => remove(e.id)} className="mt-4 self-end text-xs text-slate-400 hover:text-red-600"><Trash2 className="h-4 w-4" /></button>
                </div>
              );
            })}
          </div>
        )}
      </main>
    </div>
  );
}
