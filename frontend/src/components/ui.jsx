import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Loader2 } from "lucide-react";

export const Spinner = ({ className = "h-6 w-6" }) => <Loader2 className={`animate-spin text-brand-600 ${className}`} />;

export function Card({ title, subtitle, action, children, className = "" }) {
  return (
    <div className={`card p-5 ${className}`}>
      {(title || action) && (
        <div className="mb-4 flex items-start justify-between gap-3">
          <div>
            {title && <h3 className="font-semibold text-slate-900">{title}</h3>}
            {subtitle && <p className="sub mt-0.5">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </div>
  );
}

export function Stat({ label, value, icon: Icon, hint }) {
  return (
    <div className="card flex items-center gap-4 p-4">
      {Icon && <div className="rounded-xl bg-brand-50 p-3 text-brand-600"><Icon className="h-5 w-5" /></div>}
      <div>
        <div className="text-2xl font-bold text-slate-900">{value}</div>
        <div className="text-xs font-medium text-slate-500">{label}</div>
        {hint && <div className="text-[11px] text-slate-400">{hint}</div>}
      </div>
    </div>
  );
}

const BAND = {
  high: "bg-red-50 text-red-700 ring-red-200",
  medium: "bg-amber-50 text-amber-700 ring-amber-200",
  low: "bg-slate-100 text-slate-600 ring-slate-200",
};
export const BandBadge = ({ band }) => (
  <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase ring-1 ${BAND[band] || BAND.low}`}>
    {band} freq.
  </span>
);

export const Badge = ({ children, color = "slate" }) => {
  const c = {
    slate: "bg-slate-100 text-slate-700", brand: "bg-brand-50 text-brand-700", green: "bg-emerald-50 text-emerald-700",
    amber: "bg-amber-50 text-amber-700", red: "bg-red-50 text-red-700",
  }[color];
  return <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ${c}`}>{children}</span>;
};

export function Empty({ icon: Icon, title, children }) {
  return (
    <div className="card flex flex-col items-center justify-center gap-2 p-10 text-center">
      {Icon && <Icon className="h-10 w-10 text-slate-300" />}
      <div className="font-semibold text-slate-700">{title}</div>
      <div className="max-w-md text-sm text-slate-500">{children}</div>
    </div>
  );
}

export function ScoreBar({ value }) {
  const pct = Math.round((value || 0) * 100);
  const color = value >= 0.55 ? "bg-red-500" : value >= 0.3 ? "bg-amber-500" : "bg-slate-400";
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-24 overflow-hidden rounded-full bg-slate-100"><div className={`h-full ${color}`} style={{ width: `${pct}%` }} /></div>
      <span className="w-9 text-xs font-semibold text-slate-600">{pct}%</span>
    </div>
  );
}

export const Markdown = ({ children }) => (
  <div className="prose prose-sm max-w-none prose-headings:text-slate-900 prose-pre:bg-slate-900 prose-table:text-sm">
    <ReactMarkdown remarkPlugins={[remarkGfm]}>{children || ""}</ReactMarkdown>
  </div>
);

export const Alert = ({ kind = "info", children }) => {
  const c = { info: "bg-brand-50 text-brand-900 border-brand-200", warn: "bg-amber-50 text-amber-900 border-amber-200", error: "bg-red-50 text-red-800 border-red-200" }[kind];
  return <div className={`rounded-xl border px-4 py-3 text-sm ${c}`}>{children}</div>;
};

export const CHART_COLORS = ["#4f46e5", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#ec4899", "#14b8a6", "#64748b"];
