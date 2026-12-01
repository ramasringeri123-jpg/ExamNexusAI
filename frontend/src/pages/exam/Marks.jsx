import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BarChart3 } from "lucide-react";
import { api } from "../../api";
import { BandBadge, Card, CHART_COLORS, Empty, Spinner } from "../../components/ui";

function QList({ items }) {
  if (!items.length) return <div className="text-sm text-slate-400">None found.</div>;
  return (
    <ul className="divide-y">
      {items.map((c) => (
        <li key={c.id} className="flex items-start justify-between gap-3 py-2 text-sm">
          <div><div>{c.representative}</div><div className="text-xs text-slate-500">{c.count}× • {c.years.join(", ")} • {c.common_marks}M {c.topic_name && `• ${c.topic_name}`}</div></div>
          <BandBadge band={c.band} />
        </li>
      ))}
    </ul>
  );
}

export default function Marks() {
  const { exam } = useOutletContext();
  const [d, setD] = useState(null);
  useEffect(() => { api.get(`/exams/${exam.id}/marks`).then((r) => setD(r.data)); }, [exam.id]);
  if (!d) return <Spinner />;
  if (!d.distribution.some((x) => x.count)) return <Empty icon={BarChart3} title="No marks data yet">Run the analysis after uploading question papers.</Empty>;

  const used = d.categories.filter((k) => d.distribution.find((x) => x.marks === k)?.count);
  const most = [...d.distribution].sort((a, b) => b.count - a.count)[0];

  return (
    <div className="space-y-6">
      <div><h1 className="h-page">Marks-based analysis</h1><p className="sub">Most frequently asked mark category: <b>{most.marks === "unknown" ? "unknown" : `${most.marks} marks`}</b> ({most.count} questions).</p></div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Questions by mark category">
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={d.distribution.filter((x) => x.count)}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="marks" tickFormatter={(v) => (v === "unknown" ? "?" : `${v}M`)} /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="count" fill="#4f46e5" radius={[6, 6, 0, 0]} /></BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Mark categories per year">
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={d.by_year}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="year" /><YAxis allowDecimals={false} /><Tooltip /><Legend />
              {used.map((k, i) => <Bar key={k} dataKey={k} name={k === "unknown" ? "unknown" : `${k}M`} stackId="a" fill={CHART_COLORS[i % CHART_COLORS.length]} />)}
            </BarChart>
          </ResponsiveContainer>
        </Card>
      </div>

      <Card title="Topic-wise marks distribution" subtitle="Number of questions per mark category, and average marks per topic">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="border-b text-left text-xs uppercase text-slate-500"><tr><th className="p-2">Topic</th>{used.map((k) => <th key={k} className="p-2 text-center">{k === "unknown" ? "?" : `${k}M`}</th>)}<th className="p-2 text-center">Avg</th><th className="p-2 text-center">Total marks</th></tr></thead>
            <tbody className="divide-y">
              {d.topic_matrix.map((r) => (
                <tr key={r.topic}><td className="p-2 font-medium">{r.topic}</td>
                  {used.map((k) => <td key={k} className="p-2 text-center"><span className={r[k] ? "rounded-md bg-brand-50 px-2 py-0.5 font-semibold text-brand-700" : "text-slate-300"}>{r[k] || "·"}</span></td>)}
                  <td className="p-2 text-center">{r.avg_marks ?? "—"}</td><td className="p-2 text-center font-semibold">{r.total_marks}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Important long-answer (10M+)"><QList items={d.long_answer} /></Card>
        <Card title="Medium answers (6–9M)"><QList items={d.medium_answer} /></Card>
        <Card title="Important short-answer (≤5M)"><QList items={d.short_answer} /></Card>
      </div>
    </div>
  );
}
