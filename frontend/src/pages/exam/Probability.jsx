import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Info, TrendingDown, TrendingUp, Minus } from "lucide-react";
import { api } from "../../api";
import { Alert, BandBadge, Card, CHART_COLORS, Empty, ScoreBar, Spinner } from "../../components/ui";

const TrendIcon = ({ t }) => (t === "rising" ? <TrendingUp className="h-4 w-4 text-red-500" /> : t === "falling" ? <TrendingDown className="h-4 w-4 text-slate-400" /> : <Minus className="h-4 w-4 text-slate-400" />);

export default function Probability() {
  const { exam } = useOutletContext();
  const [d, setD] = useState(null);
  const [tab, setTab] = useState("high");
  useEffect(() => { api.get(`/exams/${exam.id}/probability`).then((r) => setD(r.data)); }, [exam.id]);
  if (!d) return <Spinner />;
  if (!d.topics.length) return <Empty icon={TrendingUp} title="No trend data yet">Run the analysis first.</Empty>;

  return (
    <div className="space-y-6">
      <div><h1 className="h-page">Question probability analyzer</h1>
        <p className="sub">Years analysed: {d.years_analyzed.join(", ")} {d.target_year && <>• estimating for <b>{d.target_year}</b></>}</p></div>
      <Alert kind="info"><Info className="mr-1 inline h-4 w-4" /> {d.disclaimer}</Alert>

      <Card title="Estimated appearance score by topic" subtitle="Combines year coverage, recency, share of questions and the strongest question in the topic">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="border-b text-left text-xs uppercase text-slate-500"><tr><th className="p-2">Topic</th><th className="p-2">Band</th><th className="p-2">Score</th><th className="p-2">Years asked</th><th className="p-2">Trend</th><th className="p-2">Qs</th></tr></thead>
            <tbody className="divide-y">
              {d.topics.map((t) => (
                <tr key={t.id}><td className="p-2"><div className="font-medium">{t.name}</div><div className="text-xs text-slate-500">{t.unit}</div></td>
                  <td className="p-2"><BandBadge band={t.band} /></td><td className="p-2"><ScoreBar value={t.score} /></td>
                  <td className="p-2 text-xs">{t.stats?.years?.join(", ")}</td>
                  <td className="p-2"><span className="flex items-center gap-1 text-xs"><TrendIcon t={t.stats?.trend} /> {t.stats?.trend}</span></td>
                  <td className="p-2">{t.stats?.question_count}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {d.topic_trend.length > 1 && (
        <Card title="Topic recurrence over the years" subtitle="Questions per year for the top topics">
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={d.topic_trend}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="year" /><YAxis allowDecimals={false} /><Tooltip /><Legend />
              {d.trend_topics.map((t, i) => <Line key={t} type="monotone" dataKey={t} stroke={CHART_COLORS[i]} strokeWidth={2} dot />)}
            </LineChart>
          </ResponsiveContainer>
        </Card>
      )}

      <Card title="Questions by historical frequency">
        <div className="mb-4 flex gap-2">
          {["high", "medium", "low"].map((b) => (
            <button key={b} onClick={() => setTab(b)} className={`rounded-xl px-4 py-1.5 text-sm font-medium capitalize ${tab === b ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-600"}`}>{b} ({d.questions[b].length})</button>
          ))}
        </div>
        <ul className="divide-y">
          {d.questions[tab].map((c) => (
            <li key={c.id} className="py-3">
              <div className="flex items-start justify-between gap-3"><div className="text-sm font-medium">{c.representative}</div><ScoreBar value={c.score} /></div>
              <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
                <span>Asked {c.score_breakdown.appearances}/{c.score_breakdown.exam_years_analyzed} years ({c.years.join(", ")})</span>
                {c.score_breakdown.mean_gap && <span>Repeats every ~{c.score_breakdown.mean_gap} yr</span>}
                {c.common_marks && <span>{c.common_marks} marks</span>}
                {c.topic_name && <span>Topic: {c.topic_name}</span>}
                <span title="frequency / recency / interval / topic / marks">
                  F {Math.round(c.score_breakdown.frequency * 100)} · R {Math.round(c.score_breakdown.recency * 100)} · I {Math.round(c.score_breakdown.interval_due * 100)} · T {Math.round(c.score_breakdown.topic_strength * 100)} · M {Math.round(c.score_breakdown.marks_weight * 100)}
                </span>
              </div>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
