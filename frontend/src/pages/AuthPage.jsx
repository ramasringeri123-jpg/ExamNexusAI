import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { BrainCircuit, Repeat, Target, FileDown } from "lucide-react";
import { useAuth } from "../auth";
import { errMsg } from "../api";
import { Alert } from "../components/ui";

export default function AuthPage({ mode }) {
  const { user, login, register } = useAuth();
  const nav = useNavigate();
  const [f, setF] = useState({ name: "", email: "", password: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to="/" replace />;
  const isLogin = mode === "login";

  const submit = async (e) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      isLogin ? await login(f.email, f.password) : await register(f.name, f.email, f.password);
      nav("/");
    } catch (e) {
      setErr(errMsg(e));
    } finally {
      setBusy(false);
    }
  };

  const feats = [
    [Repeat, "Finds repeated & similar questions across 5–20 past papers"],
    [Target, "Ranks topics by historical frequency, recency and marks"],
    [BrainCircuit, "Writes mark-wise answers grounded in your own notes"],
    [FileDown, "Researches the exam online and exports a PDF study pack"],
  ];

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="hidden flex-col justify-between bg-gradient-to-br from-brand-900 via-brand-700 to-brand-500 p-12 text-white lg:flex">
        <div className="flex items-center gap-2 text-xl font-bold"><BrainCircuit /> ExamNexus AI</div>
        <div>
          <h1 className="text-4xl font-bold leading-tight">Prepare strategically,<br />not randomly.</h1>
          <ul className="mt-8 space-y-4">
            {feats.map(([I, t]) => (
              <li key={t} className="flex items-center gap-3 text-brand-100"><I className="h-5 w-5 shrink-0 text-white" /> {t}</li>
            ))}
          </ul>
        </div>
        <p className="text-xs text-brand-200">Predictions are historical estimates, not guarantees.</p>
      </div>
      <div className="flex items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm space-y-4">
          <div>
            <h2 className="text-2xl font-bold">{isLogin ? "Welcome back" : "Create your account"}</h2>
            <p className="sub">{isLogin ? "Log in to your study dashboard." : "Start organising your exam prep."}</p>
          </div>
          {err && <Alert kind="error">{err}</Alert>}
          {!isLogin && (
            <div><label className="label">Name</label><input className="input" required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></div>
          )}
          <div><label className="label">Email</label><input className="input" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></div>
          <div><label className="label">Password</label><input className="input" type="password" minLength={6} required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></div>
          <button className="btn-primary w-full" disabled={busy}>{busy ? "Please wait…" : isLogin ? "Log in" : "Create account"}</button>
          <p className="text-center text-sm text-slate-500">
            {isLogin ? "New here? " : "Already have an account? "}
            <Link className="font-medium text-brand-600" to={isLogin ? "/register" : "/login"}>{isLogin ? "Create an account" : "Log in"}</Link>
          </p>
        </form>
      </div>
    </div>
  );
}
