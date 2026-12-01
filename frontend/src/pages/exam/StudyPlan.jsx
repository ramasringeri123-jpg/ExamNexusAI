import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CalendarCheck, CheckCircle2, Dumbbell, Lightbulb } from "lucide-react";
import { api } from "../../api";
import { BandBadge, Card, Empty, Spinner } from "../../components/ui";

const RATINGS = [[0, "Didn't know", "bg-red-50 text-red-700"], [0.5, "Partly", "bg-amber-50 text-amber-700"], [1, "Confident", "bg-emerald-50 text-emerald-700"]];

export default function StudyPlan() {
  const { exam } = useOutletContext();
  const [plan, setPlan] = useState(null);
  const [hours, setHours] = useState(3);
  const [practice, setPractice] = useState(null);
  const [ratings, setRatings] = useState({});

  const load = () => api.get(`/exams/${exam.id}/recommendations`, { params: { hours_per_day: hours } }).then((r) => setPlan(r.data));
  useEffect(() => { load(); }, [exam.id, hours]);

  const startPractice = async () => { setRatings({}); setPractice((await api.get(`/exams/${exam.id}/practice`, { params: { n: 10 } })).data); };
  const submit = async () => {
    const list = Object.entries(ratings).map(([question_id, rating]) => ({ question_id: Number(question_id), rating }));
    await api.post(`/exams/${exam.id}/practice`, { ratings: list });
    setPractice(null);
    load();
  };
  const setMastery = async (topic_name, mastery) => { await api.post(`/exams/${exam.id}/mastery`, { topic_name, mastery }); load(); };

  if (!plan) return <Spinner />;
  if (!plan.ranked_topics.length) return <Empty icon={CalendarCheck} title="No plan yet">Run the analysis to get topic priorities.</Empty>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div><h1 className="h-page">Personalised study plan</h1><p className="sub">{plan.days_left} day(s) to the exam • priority = historical score × your weakness × marks weight</p></div>
        <div className="flex items-center gap-2 text-sm"><label>Hours / day</label><input type="number" min={1} max={16} className="input w-20" value={hours} onChange={(e) => setHours(Number(e.target.value) || 3)} /></div>
      </div>

      <Card title="Recommendations" action={<Lightbulb className="h-5 w-5 text-amber-500" />}>
        <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">{plan.tips.map((t) => <li key={t}>{t}</li>)}</ul>
      </Card>

      <Card title="Practice to find your weak topics" subtitle="Rate yourself honestly on high-probability questions — your mastery updates the plan."
        action={!practice && <button className="btn-primary" onClick={startPractice}><Dumbbell className="h-4 w-4" /> Start practice (10 Qs)</button>}>
        {practice && (
          <div className="space-y-3">
            {practice.map((q, i) => (
              <div key={q.cluster_id} className="rounded-xl border p-3">
                <div className="text-sm"><b>{i + 1}.</b> {q.text} <span className="text-xs text-slate-400">{q.marks ? `(${q.marks}M)` : ""} {q.topic && `• ${q.topic}`}</span></div>
                <div className="mt-2 flex gap-2">
                  {RATINGS.map(([v, l, c]) => (
                    <button key={l} onClick={() => setRatings({ ...ratings, [q.question_id]: v })}
                      className={`rounded-lg px-3 py-1 text-xs font-medium ring-1 ring-slate-200 ${ratings[q.question_id] === v ? c + " ring-2" : "bg-white"}`}>{l}</button>
                  ))}
                </div>
              </div>
            ))}
            <div className="flex justify-end gap-2"><button className="btn-ghost" onClick={() => setPractice(null)}>Cancel</button>
              <button className="btn-primary" onClick={submit} disabled={!Object.keys(ratings).length}><CheckCircle2 className="h-4 w-4" /> Save ratings</button></div>
          </div>
        )}
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Topic priority" subtitle="Click a level to set your mastery manually">
          <ul className="divide-y">
            {plan.ranked_topics.map((t) => (
              <li key={t.id} className="py-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="min-w-0"><div className="truncate text-sm font-medium">{t.name} {t.weak && t.attempts > 0 && <span className="ml-1 text-xs font-semibold text-red-600">weak</span>}</div>
                    <div className="text-xs text-slate-500">~{t.suggested_hours} h • mastery {Math.round(t.mastery * 100)}%</div></div>
                  <BandBadge band={t.band} />
                </div>
                <div className="mt-1.5 flex gap-1">
                  {[0, 0.25, 0.5, 0.75, 1].map((m) => (
                    <button key={m} title={`${m * 100}%`} onClick={() => setMastery(t.name, m)} className={`h-2 flex-1 rounded-full ${t.mastery >= m && m > 0 ? "bg-emerald-500" : "bg-slate-200"}`} />
                  ))}
                </div>
              </li>
            ))}
          </ul>
        </Card>
        <div className="space-y-6">
          <Card title="Suggested hours per topic">
            <ResponsiveContainer width="100%" height={Math.max(200, plan.ranked_topics.length * 28)}>
              <BarChart data={plan.ranked_topics} layout="vertical" margin={{ left: 20 }}><CartesianGrid strokeDasharray="3 3" horizontal={false} /><XAxis type="number" /><YAxis type="category" dataKey="name" width={140} tick={{ fontSize: 11 }} /><Tooltip /><Bar dataKey="suggested_hours" fill="#4f46e5" radius={[0, 6, 6, 0]} /></BarChart>
            </ResponsiveContainer>
          </Card>
          <Card title="Day-by-day schedule">
            <ul className="max-h-96 space-y-2 overflow-y-auto">
              {plan.schedule.map((d) => (
                <li key={d.date} className="rounded-xl bg-slate-50 p-3 text-sm">
                  <div className="font-semibold text-brand-700">{new Date(d.date).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" })}</div>
                  <ul className="mt-1 text-slate-700">{d.items.map((it, i) => <li key={i}>• {it.topic} <span className="text-xs text-slate-400">({it.hours} h)</span></li>)}</ul>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}
