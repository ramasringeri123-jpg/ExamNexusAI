import { useState } from "react";
import { RefreshCw, Sparkles } from "lucide-react";
import { api, errMsg } from "../api";
import { Alert, Badge, Markdown, Spinner } from "./ui";

/** Shows a grounded, mark-based answer for a question group (cluster). */
export default function AnswerPanel({ examId, clusterId }) {
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const run = async (regenerate = false) => {
    setBusy(true);
    setErr("");
    try {
      setRes((await api.post(`/exams/${examId}/clusters/${clusterId}/answer`, null, { params: { regenerate } })).data);
    } catch (e) {
      setErr(errMsg(e));
    } finally {
      setBusy(false);
    }
  };

  if (!res && !busy)
    return <button className="btn-secondary text-xs" onClick={() => run()}><Sparkles className="h-3.5 w-3.5" /> Generate mark-wise answer</button>;

  return (
    <div className="rounded-xl border border-brand-100 bg-brand-50/40 p-4">
      {busy && <div className="flex items-center gap-2 text-sm text-slate-600"><Spinner className="h-4 w-4" /> Retrieving your material and writing the answer…</div>}
      {err && <Alert kind="error">{err}</Alert>}
      {res && !busy && (
        <>
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <Badge color="brand">{res.generated_by}</Badge>
            {res.marks && <Badge>{res.marks} marks</Badge>}
            {res.cached && <Badge>cached</Badge>}
            <button className="btn-ghost ml-auto px-2 py-1 text-xs" onClick={() => run(true)}><RefreshCw className="h-3.5 w-3.5" /> Regenerate</button>
          </div>
          <Markdown>{res.answer}</Markdown>
          {res.sources?.length > 0 && (
            <details className="mt-3 text-xs">
              <summary className="cursor-pointer font-medium text-slate-600">Sources ({res.sources.length})</summary>
              <ul className="mt-2 space-y-2">
                {res.sources.map((s) => (
                  <li key={s.id} className="rounded-lg bg-white p-2"><b>[{s.id}]</b> {s.filename} <span className="text-slate-400">({s.doc_type}, sim {s.score})</span>
                    <div className="mt-1 line-clamp-3 text-slate-500">{s.excerpt}</div></li>
                ))}
              </ul>
            </details>
          )}
        </>
      )}
    </div>
  );
}
