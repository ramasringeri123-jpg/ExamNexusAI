import { useEffect, useState } from "react";
import { Link, useOutletContext } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { FileDown, FileText, Layers, ListChecks, Repeat } from "lucide-react";
import { api, downloadBlob, errMsg } from "../../api";
import { Alert, BandBadge, Card, Empty, ScoreBar, Spinner, Stat } from "../../components/ui";

const BAND_FILL = { high: "#ef4444", medium: "#f59e0b", low: "#94a3b8" };

export default function Overview() {
  const { exam } = useOutletContext();
  const [d, setD] = useState(null);
  const [pdf, setPdf] = useState({ busy: false, answers: false, count: 10, err: "" });

  useEffect(() => { api.get(`/exams/${exam.id}/overview`).then((r) => setD(r.data)); }, [exam.id]);

  const exportPdf = async () => {
    setPdf((p) => ({ ...p, busy: true, err: "" }));
    try {
      const r = await api.post(`/exams/${exam.id}/report`, { include_answers: pdf.answers, answer_count: pdf.count });
      await downloadBlob(`/exams/${exam.id}/report`, r.data.filename);
    } catch (e) {
      setPdf((p) => ({ ...p, err: errMsg(e) }));
    } finally {
      setPdf((p) => ({ ...p, busy: false }));
    }
  };

  if (!d) return <Spinner />;
  if (!d.totals.questions)
    return (
      <Empty icon={FileText} title="No analysis yet">
        Go to <Link className="text-brand-600" to="../documents">Documents</Link>, upload previous-year papers (and notes), then press <b>Run AI analysis</b>.
        You can also use <Link className="text-brand-600" to="../research">Web Research</Link> to find papers online.
      </Empty>
    );

  const bands = ["high", "medium", "low"].map((b) => ({ name: b, value: d.band_counts[b] || 0 }));

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat icon={FileText} label="Question papers" value={d.totals.papers} hint={d.totals.years.join(", ")} />
        <Stat icon={ListChecks} label="Questions extracted" value={d.totals.questions} />
        <Stat icon={Repeat} label="Repeated question groups" value={d.totals.repeated} hint={`${d.totals.clusters} unique groups`} />
        <Stat icon={Layers} label="Topics detected" value={d.totals.topics} />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Questions per exam year" className="lg:col-span-2">
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={d.questions_per_year}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="year" /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="count" fill="#4f46e5" radius={[6, 6, 0, 0]} /></BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Historical frequency bands" subtitle="Question groups">
          <ResponsiveContainer width="100%" height={240}>
            <PieChart><Pie data={bands} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85} label>{bands.map((b) => <Cell key={b.name} fill={BAND_FILL[b.name]} />)}</Pie><Tooltip /></PieChart>
          </ResponsiveContainer>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Top questions to prepare" action={<Link to="../probability" className="text-sm text-brand-600">See all →</Link>}>
          <ul className="divide-y">
            {d.top_clusters.map((c) => (
              <li key={c.id} className="flex items-start justify-between gap-3 py-2.5">
                <div className="min-w-0">
                  <div className="text-sm text-slate-800">{c.representative}</div>
                  <div className="mt-0.5 text-xs text-slate-500">{c.count}× • {c.years.join(", ")} {c.common_marks ? `• ${c.common_marks} marks` : ""}</div>
                </div>
                <BandBadge band={c.band} />
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Most important topics" action={<Link to="../topics" className="text-sm text-brand-600">Topics →</Link>}>
          <ul className="divide-y">
            {d.top_topics.map((t) => (
              <li key={t.id} className="flex items-center justify-between gap-3 py-2.5">
                <div className="min-w-0"><div className="truncate text-sm font-medium">{t.name}</div><div className="text-xs text-slate-500">{t.unit || "—"} • {t.stats?.question_count} Qs • trend: {t.stats?.trend}</div></div>
                <ScoreBar value={t.score} />
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card title="Download PDF study pack" subtitle="Topic ranking, repeated questions with years, marks analysis, topic-wise question bank and web research — in one PDF.">
        {pdf.err && <div className="mb-3"><Alert kind="error">{pdf.err}</Alert></div>}
        <div className="flex flex-wrap items-center gap-4">
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={pdf.answers} onChange={(e) => setPdf({ ...pdf, answers: e.target.checked })} /> Include model answers for top</label>
          <input type="number" min={1} max={40} className="input w-20" value={pdf.count} onChange={(e) => setPdf({ ...pdf, count: Number(e.target.value) })} disabled={!pdf.answers} />
          <span className="text-sm text-slate-500">questions {pdf.answers && "(uses your LLM; may take a few minutes)"}</span>
          <button className="btn-primary ml-auto" onClick={exportPdf} disabled={pdf.busy}><FileDown className="h-4 w-4" /> {pdf.busy ? "Generating…" : "Generate PDF"}</button>
        </div>
      </Card>
      <p className="text-center text-xs text-slate-400">All scores are historical estimates from the papers you uploaded — not guarantees of what will be asked.</p>
    </div>
  );
}
