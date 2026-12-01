import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { Layers, Pencil, Plus } from "lucide-react";
import { api, errMsg } from "../../api";
import { Alert, BandBadge, Badge, Empty, ScoreBar, Spinner } from "../../components/ui";

export default function Topics() {
  const { exam } = useOutletContext();
  const [data, setData] = useState(null);
  const [sel, setSel] = useState(null);
  const [newT, setNewT] = useState({ name: "", unit: "" });
  const [err, setErr] = useState("");

  const load = () => api.get(`/exams/${exam.id}/topics`).then((r) => { setData(r.data); setSel((s) => s ?? r.data.topics[0]?.id ?? null); });
  useEffect(() => { load(); }, [exam.id]);

  const move = async (qid, topic_id) => {
    try { await api.patch(`/exams/${exam.id}/questions/${qid}/topic`, { topic_id: Number(topic_id) }); load(); } catch (e) { setErr(errMsg(e)); }
  };
  const add = async (e) => {
    e.preventDefault();
    if (!newT.name.trim()) return;
    await api.post(`/exams/${exam.id}/topics`, newT);
    setNewT({ name: "", unit: "" });
    load();
  };
  const rename = async (t) => {
    const name = prompt("Rename topic", t.name);
    if (name) { await api.patch(`/exams/${exam.id}/topics/${t.id}`, { name, unit: t.unit }); load(); }
  };

  if (!data) return <Spinner />;
  if (!data.topics.length) return <Empty icon={Layers} title="No topics yet">Run the analysis. Paste your syllabus in <b>Exam Details</b> for syllabus-based classification.</Empty>;

  const topic = data.topics.find((t) => t.id === sel);
  const byUnit = data.units;

  return (
    <div className="space-y-5">
      <div><h1 className="h-page">Topics & classification</h1>
        <p className="sub">{exam.syllabus_text ? "Questions are mapped to your syllabus units." : "Topics were discovered automatically. Paste the syllabus in Exam Details for unit-wise mapping."} Move any question to correct its topic.</p></div>
      {err && <Alert kind="error">{err}</Alert>}
      <div className="grid gap-6 lg:grid-cols-[340px_1fr]">
        <div className="card max-h-[75vh] overflow-y-auto p-3">
          {byUnit.map((u) => (
            <div key={u.unit} className="mb-3">
              <div className="px-2 py-1 text-[11px] font-bold uppercase tracking-wide text-slate-400">{u.unit}</div>
              {u.topic_ids.map((id) => {
                const t = data.topics.find((x) => x.id === id);
                return (
                  <button key={id} onClick={() => setSel(id)} className={`flex w-full items-center justify-between gap-2 rounded-xl px-3 py-2 text-left text-sm ${sel === id ? "bg-brand-50 text-brand-800" : "hover:bg-slate-50"}`}>
                    <span className="truncate">{t.name}</span><span className="shrink-0 text-xs text-slate-500">{t.questions.length}</span>
                  </button>
                );
              })}
            </div>
          ))}
          <form onSubmit={add} className="mt-2 space-y-2 border-t p-2 pt-3">
            <input className="input" placeholder="New topic name" value={newT.name} onChange={(e) => setNewT({ ...newT, name: e.target.value })} />
            <input className="input" placeholder="Unit (optional)" value={newT.unit} onChange={(e) => setNewT({ ...newT, unit: e.target.value })} />
            <button className="btn-secondary w-full"><Plus className="h-4 w-4" /> Add topic</button>
          </form>
        </div>

        {topic && (
          <div className="card p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="flex items-center gap-2 text-lg font-semibold">{topic.name}<button onClick={() => rename(topic)} className="text-slate-400 hover:text-brand-600"><Pencil className="h-4 w-4" /></button></h2>
                <div className="mt-1 flex flex-wrap gap-2">
                  <BandBadge band={topic.band} />
                  {topic.unit && <Badge>{topic.unit}</Badge>}
                  {topic.stats?.trend && <Badge color="brand">trend: {topic.stats.trend}</Badge>}
                  {topic.keywords?.map((k) => <Badge key={k}>{k}</Badge>)}
                </div>
              </div>
              <ScoreBar value={topic.score} />
            </div>
            <div className="mt-4 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
              <div className="rounded-xl bg-slate-50 p-3"><div className="text-xs text-slate-500">Questions</div><div className="font-semibold">{topic.stats?.question_count ?? 0}</div></div>
              <div className="rounded-xl bg-slate-50 p-3"><div className="text-xs text-slate-500">Avg marks</div><div className="font-semibold">{topic.stats?.avg_marks ?? "—"}</div></div>
              <div className="rounded-xl bg-slate-50 p-3"><div className="text-xs text-slate-500">Years asked</div><div className="font-semibold">{topic.stats?.years?.length ?? 0}</div></div>
              <div className="rounded-xl bg-slate-50 p-3"><div className="text-xs text-slate-500">Total marks</div><div className="font-semibold">{topic.stats?.total_marks ?? 0}</div></div>
            </div>
            <div className="label mt-5">Questions in this topic</div>
            <ul className="divide-y">
              {topic.questions.map((q) => (
                <li key={q.id} className="flex flex-wrap items-center gap-3 py-2 text-sm">
                  <span className="w-12 font-semibold text-brand-700">{q.year || "—"}</span>
                  <span className="min-w-0 flex-1">{q.text} {q.marks && <span className="text-xs text-slate-400">({q.marks}M)</span>} {q.topic_manual && <Badge color="green">manual</Badge>}</span>
                  <select className="max-w-[180px] rounded-lg border border-slate-200 px-2 py-1 text-xs" value={q.topic_id || ""} onChange={(e) => move(q.id, e.target.value)}>
                    {data.topics.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                  </select>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
