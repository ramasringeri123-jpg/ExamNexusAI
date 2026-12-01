import { useEffect, useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { Eye, FileText, RefreshCw, ScanText, Trash2, UploadCloud, X } from "lucide-react";
import { api, errMsg } from "../../api";
import { Alert, Badge, Card, Empty, Spinner } from "../../components/ui";

const TYPES = [
  ["question_paper", "Previous-year question papers"],
  ["notes", "Class notes"],
  ["textbook", "Textbook / reference"],
  ["syllabus", "Syllabus"],
  ["web_material", "Other study material"],
];
const TYPE_LABEL = Object.fromEntries(TYPES);

export default function Documents() {
  const { exam, reloadExam } = useOutletContext();
  const [docs, setDocs] = useState(null);
  const [type, setType] = useState("question_paper");
  const [year, setYear] = useState("");
  const [progress, setProgress] = useState(null);
  const [err, setErr] = useState("");
  const [preview, setPreview] = useState(null);
  const [drag, setDrag] = useState(false);
  const input = useRef();

  const load = () => api.get(`/exams/${exam.id}/documents`).then((r) => setDocs(r.data));
  useEffect(() => { load(); }, [exam.id]);

  const upload = async (files) => {
    if (!files?.length) return;
    setErr("");
    const fd = new FormData();
    [...files].forEach((f) => fd.append("files", f));
    fd.append("doc_type", type);
    if (year && files.length === 1) fd.append("year", year);
    setProgress(0);
    try {
      await api.post(`/exams/${exam.id}/documents`, fd, {
        onUploadProgress: (e) => setProgress(Math.round((e.loaded * 100) / (e.total || 1))),
      });
      setYear("");
      await load();
      reloadExam();
    } catch (e) {
      setErr(errMsg(e));
    } finally {
      setProgress(null);
      if (input.current) input.current.value = "";
    }
  };

  const patch = async (id, body) => { await api.patch(`/documents/${id}`, body); load(); };
  const del = async (id) => { if (confirm("Delete this document?")) { await api.delete(`/documents/${id}`); load(); reloadExam(); } };
  const open = async (id) => setPreview((await api.get(`/documents/${id}`)).data);
  const reextract = async (id) => { setPreview((await api.post(`/documents/${id}/reextract`)).data); load(); };

  const papers = docs?.filter((d) => d.doc_type === "question_paper").length || 0;

  return (
    <div className="space-y-6">
      <div><h1 className="h-page">Documents</h1><p className="sub">Upload 5–20 previous-year papers plus notes / textbooks. Scanned PDFs are read with OCR.</p></div>

      <Card>
        <div className="mb-4 grid gap-3 sm:grid-cols-3">
          <div><label className="label">Document type</label>
            <select className="input" value={type} onChange={(e) => setType(e.target.value)}>{TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></div>
          <div><label className="label">Exam year (single paper, optional)</label>
            <input className="input" type="number" placeholder="auto-detected from file" value={year} onChange={(e) => setYear(e.target.value)} disabled={type !== "question_paper"} /></div>
          <div className="flex items-end text-xs text-slate-500">Tip: name files like <code className="mx-1 rounded bg-slate-100 px-1">TOC_2022.pdf</code> so years are detected automatically.</div>
        </div>
        <div
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files); }}
          onClick={() => input.current?.click()}
          className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed p-10 text-center transition ${drag ? "border-brand-500 bg-brand-50" : "border-slate-300 hover:border-brand-400"}`}
        >
          <UploadCloud className="h-10 w-10 text-brand-500" />
          <div className="font-medium">Drop PDFs here or click to choose</div>
          <div className="text-xs text-slate-500">PDF, scanned PDF, images (JPG/PNG) or TXT • multiple files allowed • up to 60 MB each</div>
          <input ref={input} type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.txt,.md,.tif,.tiff" hidden onChange={(e) => upload(e.target.files)} />
        </div>
        {progress !== null && (
          <div className="mt-4">
            <div className="mb-1 flex justify-between text-xs"><span>{progress < 100 ? "Uploading…" : "Extracting text (OCR if needed)…"}</span><span>{progress}%</span></div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full bg-brand-600 transition-all" style={{ width: `${progress}%` }} /></div>
          </div>
        )}
        {err && <div className="mt-3"><Alert kind="error">{err}</Alert></div>}
        {papers > 0 && papers < 5 && <div className="mt-3"><Alert kind="warn">You have {papers} question paper(s). 5 or more give much more reliable repetition and trend analysis.</Alert></div>}
      </Card>

      {docs === null ? <Spinner /> : docs.length === 0 ? (
        <Empty icon={FileText} title="No documents yet">Upload question papers to begin.</Empty>
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="border-b bg-slate-50 text-left text-xs uppercase text-slate-500">
              <tr><th className="p-3">File</th><th className="p-3">Type</th><th className="p-3">Year</th><th className="p-3">Pages</th><th className="p-3">Status</th><th className="p-3"></th></tr>
            </thead>
            <tbody className="divide-y">
              {docs.map((d) => (
                <tr key={d.id} className="hover:bg-slate-50">
                  <td className="max-w-xs p-3">
                    <div className="truncate font-medium" title={d.filename}>{d.filename}</div>
                    {d.source_url && <a href={d.source_url} target="_blank" rel="noreferrer" className="block truncate text-xs text-brand-600">{d.source_url}</a>}
                  </td>
                  <td className="p-3">
                    <select className="rounded-lg border-slate-200 bg-transparent text-xs" value={d.doc_type} onChange={(e) => patch(d.id, { doc_type: e.target.value })}>
                      {TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                    </select>
                  </td>
                  <td className="p-3">
                    <input className="w-20 rounded-lg border border-slate-200 px-2 py-1 text-xs" type="number" defaultValue={d.year || ""} placeholder="—"
                      onBlur={(e) => Number(e.target.value || 0) !== (d.year || 0) && patch(d.id, { year: e.target.value ? Number(e.target.value) : null })} />
                  </td>
                  <td className="p-3 text-slate-600">{d.page_count}</td>
                  <td className="p-3">
                    <div className="flex flex-wrap gap-1">
                      <Badge color={d.status === "extracted" ? "green" : d.status === "failed" ? "red" : "slate"}>{d.status}</Badge>
                      {d.ocr_used && <Badge color="brand"><ScanText className="h-3 w-3" /> OCR</Badge>}
                    </div>
                    {d.error && <div className="mt-1 max-w-xs text-[11px] text-amber-700">{d.error}</div>}
                  </td>
                  <td className="whitespace-nowrap p-3 text-right">
                    <button className="btn-ghost px-2" title="Preview" onClick={() => open(d.id)}><Eye className="h-4 w-4" /></button>
                    <button className="btn-ghost px-2" title="Re-extract" onClick={() => reextract(d.id)}><RefreshCw className="h-4 w-4" /></button>
                    <button className="btn-ghost px-2 hover:text-red-600" title="Delete" onClick={() => del(d.id)}><Trash2 className="h-4 w-4" /></button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {preview && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4" onClick={() => setPreview(null)}>
          <div className="card flex max-h-[85vh] w-full max-w-3xl flex-col" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between border-b p-4">
              <div><div className="font-semibold">{preview.filename}</div><div className="text-xs text-slate-500">{TYPE_LABEL[preview.doc_type]} • {preview.page_count} pages • {preview.char_count.toLocaleString()} characters</div></div>
              <button className="btn-ghost" onClick={() => setPreview(null)}><X className="h-4 w-4" /></button>
            </div>
            <pre className="flex-1 overflow-auto whitespace-pre-wrap p-4 font-mono text-xs text-slate-700">{preview.preview || "(no text extracted)"}</pre>
          </div>
        </div>
      )}
    </div>
  );
}
