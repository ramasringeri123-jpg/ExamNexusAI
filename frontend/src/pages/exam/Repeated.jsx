import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { ChevronDown, ChevronRight, Copy, Repeat, Search } from "lucide-react";
import { api } from "../../api";
import { Badge, BandBadge, Empty, ScoreBar, Spinner } from "../../components/ui";
import AnswerPanel from "../../components/AnswerPanel";

export default function Repeated() {
  const { exam } = useOutletContext();
  const [rows, setRows] = useState(null);
  const [topics, setTopics] = useState([]);
  const [f, setF] = useState({ min_count: 2, sort: "count", topic_id: "", band: "", q: "" });
  const [open, setOpen] = useState({});

  useEffect(() => { api.get(`/exams/${exam.id}/topics`).then((r) => setTopics(r.data.topics)); }, [exam.id]);
  useEffect(() => {
    const params = Object.fromEntries(Object.entries(f).filter(([, v]) => v !== ""));
    const t = setTimeout(() => api.get(`/exams/${exam.id}/clusters`, { params }).then((r) => setRows(r.data)), 200);
    return () => clearTimeout(t);
  }, [exam.id, f]);

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  return (
    <div className="space-y-5">
      <div><h1 className="h-page">Repeated & similar questions</h1>
        <p className="sub">Exact repeats and semantically similar questions (same meaning, different wording) grouped using Sentence-Transformer embeddings.</p></div>

      <div className="card grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-5">
        <div className="relative lg:col-span-2"><Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" /><input className="input pl-9" placeholder="Search questions…" value={f.q} onChange={set("q")} /></div>
        <select className="input" value={f.min_count} onChange={set("min_count")}>
          <option value={1}>All questions</option><option value={2}>Asked 2+ times</option><option value={3}>Asked 3+ times</option><option value={4}>Asked 4+ times</option>
        </select>
        <select className="input" value={f.topic_id} onChange={set("topic_id")}><option value="">All topics</option>{topics.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select>
        <select className="input" value={f.sort} onChange={set("sort")}>
          <option value="count">Most repeated</option><option value="score">Highest historical score</option><option value="recent">Most recent</option><option value="marks">Highest marks</option>
        </select>
      </div>

      {rows === null ? <Spinner /> : rows.length === 0 ? (
        <Empty icon={Repeat} title="Nothing here yet">Run the analysis, or lower the "asked N+ times" filter.</Empty>
      ) : (
        <div className="space-y-3">
          <div className="text-sm text-slate-500">{rows.length} question groups</div>
          {rows.map((c) => (
            <div key={c.id} className="card p-4">
              <button className="flex w-full items-start gap-3 text-left" onClick={() => setOpen({ ...open, [c.id]: !open[c.id] })}>
                {open[c.id] ? <ChevronDown className="mt-1 h-4 w-4 shrink-0" /> : <ChevronRight className="mt-1 h-4 w-4 shrink-0" />}
                <div className="flex h-10 w-10 shrink-0 flex-col items-center justify-center rounded-xl bg-brand-600 text-white"><span className="text-sm font-bold leading-none">{c.count}×</span></div>
                <div className="min-w-0 flex-1">
                  <div className="font-medium text-slate-900">{c.representative}</div>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2">
                    <BandBadge band={c.band} />
                    {c.has_exact_repeat && <Badge color="green"><Copy className="h-3 w-3" /> exact repeat</Badge>}
                    {c.variation_count > 1 && <Badge color="brand">{c.variation_count} wordings</Badge>}
                    {c.common_marks && <Badge>{c.common_marks} marks</Badge>}
                    {c.topic_name && <Badge color="amber">{c.topic_name}</Badge>}
                    <span className="text-xs text-slate-500">Years: {c.years.join(", ") || "unknown"}</span>
                  </div>
                </div>
                <ScoreBar value={c.score} />
              </button>
              {open[c.id] && (
                <div className="mt-4 space-y-4 border-t pt-4 pl-7">
                  <div>
                    <div className="label">All variations</div>
                    <ul className="space-y-1.5">
                      {c.questions.map((q) => (
                        <li key={q.id} className="flex gap-3 text-sm"><span className="w-12 shrink-0 font-semibold text-brand-700">{q.year || "—"}</span>
                          <span className="flex-1 text-slate-700">{q.text}</span><span className="shrink-0 text-xs text-slate-400">{q.marks ? `${q.marks}M` : ""} {q.label && `Q${q.label}`}</span></li>
                      ))}
                    </ul>
                  </div>
                  {c.score_breakdown?.mean_gap && <div className="text-xs text-slate-500">Typical repetition gap: every {c.score_breakdown.mean_gap} year(s) • last asked {c.score_breakdown.last_year}</div>}
                  <AnswerPanel examId={exam.id} clusterId={c.id} />
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
