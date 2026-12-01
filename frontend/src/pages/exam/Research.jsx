import { useEffect, useRef, useState } from "react";
import { Link, useOutletContext } from "react-router-dom";
import { Download, ExternalLink, FileText, Globe, Search } from "lucide-react";
import { api, errMsg } from "../../api";
import { Alert, Badge, Card, Spinner } from "../../components/ui";

export default function Research() {
  const { exam, reloadExam } = useOutletContext();
  const [runs, setRuns] = useState(null);
  const [extra, setExtra] = useState("");
  const [dl, setDl] = useState(true);
  const [err, setErr] = useState("");
  const timer = useRef();

  const load = () => api.get(`/exams/${exam.id}/research`).then((r) => {
    setRuns(r.data);
    if (r.data[0]?.status === "running") {
      clearTimeout(timer.current);
      timer.current = setTimeout(load, 3000);
    } else reloadExam();
  });
  useEffect(() => { load(); return () => clearTimeout(timer.current); }, [exam.id]);

  const start = async (e) => {
    e.preventDefault();
    setErr("");
    try {
      await api.post(`/exams/${exam.id}/research`, { extra_query: extra, download_pdfs: dl });
      load();
    } catch (e) {
      setErr(errMsg(e));
    }
  };

  const r = runs?.[0];
  const running = r?.status === "running";

  return (
    <div className="space-y-6">
      <div><h1 className="h-page">Web research</h1>
        <p className="sub">Searches the internet for <b>{[exam.university, exam.subject || exam.name].filter(Boolean).join(" – ")}</b>: previous papers, syllabus, important questions and notes. PDFs found are added to your documents automatically.</p></div>

      <Card>
        <form onSubmit={start} className="flex flex-wrap items-end gap-3">
          <div className="min-w-[260px] flex-1"><label className="label">Extra search query (optional)</label>
            <input className="input" placeholder={`e.g. "${exam.subject || exam.name} 2024 question paper"`} value={extra} onChange={(e) => setExtra(e.target.value)} /></div>
          <label className="flex items-center gap-2 pb-2 text-sm"><input type="checkbox" checked={dl} onChange={(e) => setDl(e.target.checked)} /> Download PDFs found</label>
          <button className="btn-primary" disabled={running}>{running ? <><Spinner className="h-4 w-4 text-white" /> Researching…</> : <><Search className="h-4 w-4" /> Research this exam</>}</button>
        </form>
        {err && <div className="mt-3"><Alert kind="error">{err}</Alert></div>}
        {!exam.subject && !exam.university && <div className="mt-3"><Alert kind="warn">Add the university and subject in <Link to="../settings" className="underline">Exam Details</Link> for much better search results.</Alert></div>}
      </Card>

      {runs === null ? <Spinner /> : !r ? (
        <div className="card p-10 text-center text-sm text-slate-500"><Globe className="mx-auto mb-2 h-10 w-10 text-slate-300" />No research yet.</div>
      ) : running ? (
        <Card><div className="flex items-center gap-3 text-sm"><Spinner /> Searching {r.queries?.length || ""} queries, reading pages and collecting PDFs… this takes 1–3 minutes.</div></Card>
      ) : r.status === "failed" ? <Alert kind="error">Research failed: {r.error}</Alert> : (
        <>
          {r.downloaded_document_ids?.length > 0 && (
            <Alert kind="info"><Download className="mr-1 inline h-4 w-4" /> {r.downloaded_document_ids.length} PDF(s) were added to <Link to="../documents" className="underline">Documents</Link>. Re-run the analysis to include them.</Alert>
          )}
          {r.summary && <Card title="Summary"><p className="text-sm leading-relaxed text-slate-700">{r.summary}</p></Card>}
          <div className="grid gap-6 lg:grid-cols-2">
            {r.important_topics?.length > 0 && (
              <Card title="Important topics (from the web)">
                <ul className="space-y-2">{r.important_topics.map((t, i) => <li key={i} className="text-sm"><b>{t.topic}</b><div className="text-xs text-slate-500">{t.why}</div></li>)}</ul>
              </Card>
            )}
            <Card title="Important questions (from the web)">
              {r.important_questions?.length ? (
                <ol className="list-decimal space-y-1.5 pl-5 text-sm">{r.important_questions.map((q, i) => <li key={i}>{q.question} {q.marks && <Badge>{q.marks}M</Badge>} {q.topic && <span className="text-xs text-slate-400">— {q.topic}</span>}</li>)}</ol>
              ) : <div className="text-sm text-slate-400">No question-like content found.</div>}
            </Card>
          </div>
          <Card title="Study materials & sources">
            <ul className="divide-y">
              {r.materials?.map((m, i) => (
                <li key={i} className="flex items-start gap-3 py-2.5">
                  <FileText className="mt-0.5 h-4 w-4 shrink-0 text-brand-500" />
                  <div className="min-w-0 flex-1">
                    <a href={m.url} target="_blank" rel="noreferrer" className="flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline">{m.title || m.url} <ExternalLink className="h-3 w-3" /></a>
                    <div className="truncate text-xs text-slate-500">{m.url}</div>
                    {m.why && <div className="text-xs text-slate-500">{m.why}</div>}
                  </div>
                  <Badge>{m.type}</Badge>
                </li>
              ))}
            </ul>
          </Card>
          <p className="text-xs text-slate-400">Searched: {r.queries?.join(" • ")}</p>
        </>
      )}
    </div>
  );
}
