import { useCallback, useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useParams } from "react-router-dom";
import {
  ArrowLeft, BarChart3, BrainCircuit, CalendarCheck, FileUp, Globe, LayoutDashboard, Layers, MessageSquareText,
  Play, Repeat, Settings, TrendingUp,
} from "lucide-react";
import { api, errMsg } from "../../api";
import { Spinner } from "../../components/ui";

const NAV = [
  ["", "Overview", LayoutDashboard],
  ["documents", "Documents", FileUp],
  ["repeated", "Repeated Questions", Repeat],
  ["topics", "Topics", Layers],
  ["marks", "Marks Analysis", BarChart3],
  ["probability", "Probability", TrendingUp],
  ["ask", "Ask AI (RAG)", MessageSquareText],
  ["research", "Web Research", Globe],
  ["plan", "Study Plan", CalendarCheck],
  ["settings", "Exam Details", Settings],
];

export default function ExamLayout() {
  const { examId } = useParams();
  const [exam, setExam] = useState(null);
  const [err, setErr] = useState("");
  const timer = useRef(null);

  const load = useCallback(() => api.get(`/exams/${examId}`).then((r) => setExam(r.data)), [examId]);

  const poll = useCallback(() => {
    clearInterval(timer.current);
    timer.current = setInterval(async () => {
      const r = await api.get(`/exams/${examId}/status`);
      setExam((e) => ({ ...e, analysis_status: r.data.status, analysis_stage: r.data.stage, analysis_progress: r.data.progress, analysis_error: r.data.error }));
      if (r.data.status !== "running") {
        clearInterval(timer.current);
        load();
      }
    }, 1500);
  }, [examId, load]);

  useEffect(() => {
    load().then(() => {});
    return () => clearInterval(timer.current);
  }, [load]);
  useEffect(() => {
    if (exam?.analysis_status === "running") poll();
  }, [exam?.analysis_status === "running"]); // eslint-disable-line

  const analyze = async () => {
    setErr("");
    try {
      await api.post(`/exams/${examId}/analyze`);
      setExam((e) => ({ ...e, analysis_status: "running", analysis_progress: 0, analysis_stage: "Queued…" }));
      poll();
    } catch (e) {
      setErr(errMsg(e));
    }
  };

  if (!exam) return <div className="grid h-screen place-items-center"><Spinner /></div>;
  const running = exam.analysis_status === "running";

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r bg-white md:flex">
        <Link to="/" className="flex items-center gap-2 px-5 py-5 text-lg font-bold text-brand-700"><BrainCircuit /> ExamNexus AI</Link>
        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3">
          {NAV.map(([to, label, Icon]) => (
            <NavLink key={to} end={to === ""} to={to}
              className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium ${isActive ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-50"}`}>
              <Icon className="h-4 w-4" /> {label}
            </NavLink>
          ))}
        </nav>
        <Link to="/" className="m-3 flex items-center gap-2 rounded-xl px-3 py-2 text-sm text-slate-500 hover:bg-slate-50"><ArrowLeft className="h-4 w-4" /> All exams</Link>
      </aside>

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-10 border-b bg-white/90 backdrop-blur">
          <div className="flex flex-wrap items-center justify-between gap-3 px-6 py-3">
            <div className="min-w-0">
              <div className="truncate font-semibold text-slate-900">{exam.name}</div>
              <div className="truncate text-xs text-slate-500">{[exam.subject, exam.university, exam.course_code].filter(Boolean).join(" • ")}</div>
            </div>
            <div className="flex items-center gap-3">
              {running ? (
                <div className="w-72">
                  <div className="mb-1 flex justify-between text-xs text-slate-600"><span className="truncate">{exam.analysis_stage}</span><span>{exam.analysis_progress}%</span></div>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full bg-brand-600 transition-all" style={{ width: `${exam.analysis_progress}%` }} /></div>
                </div>
              ) : (
                <>
                  {exam.analysis_status === "stale" && <span className="text-xs text-amber-600">New documents added — re-run analysis</span>}
                  {exam.analysis_status === "failed" && <span className="max-w-xs truncate text-xs text-red-600" title={exam.analysis_error}>Failed: {exam.analysis_error}</span>}
                  <button className="btn-primary" onClick={analyze}><Play className="h-4 w-4" /> {exam.analysis_status === "done" ? "Re-run analysis" : "Run AI analysis"}</button>
                </>
              )}
            </div>
          </div>
          {err && <div className="px-6 pb-2 text-sm text-red-600">{err}</div>}
          <nav className="flex gap-1 overflow-x-auto px-4 pb-2 md:hidden">
            {NAV.map(([to, label]) => (
              <NavLink key={to} end={to === ""} to={to} className={({ isActive }) => `whitespace-nowrap rounded-lg px-3 py-1 text-xs ${isActive ? "bg-brand-600 text-white" : "bg-slate-100"}`}>{label}</NavLink>
            ))}
          </nav>
        </header>
        <main className="mx-auto max-w-7xl p-6">
          <Outlet context={{ exam, reloadExam: load, analyze }} key={exam.analyzed_at || "x"} />
        </main>
      </div>
    </div>
  );
}

