import { useEffect, useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { Bot, Send, User } from "lucide-react";
import { api, errMsg } from "../../api";
import { Alert, Badge, Markdown, Spinner } from "../../components/ui";

const MARKS = ["", 2, 5, 7, 8, 10, 15, 20];

export default function AskAI() {
  const { exam } = useOutletContext();
  const [msgs, setMsgs] = useState([]);
  const [q, setQ] = useState("");
  const [marks, setMarks] = useState(5);
  const [busy, setBusy] = useState(false);
  const [health, setHealth] = useState(null);
  const end = useRef();

  useEffect(() => { api.get("/health").then((r) => setHealth(r.data)); }, []);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);

  const ask = async (e) => {
    e.preventDefault();
    if (!q.trim() || busy) return;
    const question = q.trim();
    setMsgs((m) => [...m, { role: "user", text: question, marks }]);
    setQ("");
    setBusy(true);
    try {
      const r = await api.post(`/exams/${exam.id}/ask`, { question, marks: marks ? Number(marks) : null });
      setMsgs((m) => [...m, { role: "ai", ...r.data }]);
    } catch (e) {
      setMsgs((m) => [...m, { role: "ai", error: errMsg(e) }]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex h-[calc(100vh-150px)] flex-col">
      <div className="mb-3"><h1 className="h-page">Ask AI</h1>
        <p className="sub">Answers are retrieved from <b>your uploaded notes, textbooks and web material</b> (RAG) and written to match the marks.</p></div>
      {health && !health.llm.enabled && <div className="mb-3"><Alert kind="warn">No LLM key configured — you'll get extractive answers (key points from your material). Add a key in backend/.env for full answers.</Alert></div>}

      <div className="card flex-1 space-y-4 overflow-y-auto p-5">
        {msgs.length === 0 && (
          <div className="py-10 text-center text-sm text-slate-500">
            Try: <i>"Explain the pumping lemma for regular languages"</i> with 10 marks, or <i>"Define a DFA"</i> with 2 marks.
          </div>
        )}
        {msgs.map((m, i) => (
          <div key={i} className={`flex gap-3 ${m.role === "user" ? "justify-end" : ""}`}>
            {m.role === "ai" && <div className="h-8 w-8 shrink-0 rounded-full bg-brand-600 p-1.5 text-white"><Bot className="h-5 w-5" /></div>}
            <div className={`max-w-3xl rounded-2xl px-4 py-3 ${m.role === "user" ? "bg-brand-600 text-white" : "bg-slate-50"}`}>
              {m.role === "user" ? (
                <div className="text-sm">{m.text} {m.marks ? <span className="ml-2 rounded bg-white/20 px-1.5 text-xs">{m.marks}M</span> : null}</div>
              ) : m.error ? <Alert kind="error">{m.error}</Alert> : (
                <>
                  <Markdown>{m.answer}</Markdown>
                  <div className="mt-3 flex flex-wrap gap-2 border-t pt-2">
                    <Badge color="brand">{m.generated_by}</Badge>
                    {m.sources?.map((s) => <Badge key={s.id}>[{s.id}] {s.filename}</Badge>)}
                  </div>
                </>
              )}
            </div>
            {m.role === "user" && <div className="h-8 w-8 shrink-0 rounded-full bg-slate-200 p-1.5"><User className="h-5 w-5 text-slate-600" /></div>}
          </div>
        ))}
        {busy && <div className="flex items-center gap-2 text-sm text-slate-500"><Spinner className="h-4 w-4" /> Searching your material and writing…</div>}
        <div ref={end} />
      </div>

      <form onSubmit={ask} className="mt-3 flex gap-2">
        <select className="input w-32" value={marks} onChange={(e) => setMarks(e.target.value)}>{MARKS.map((m) => <option key={m} value={m}>{m ? `${m} marks` : "Any length"}</option>)}</select>
        <input className="input flex-1" placeholder="Ask any exam question…" value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="btn-primary" disabled={busy}><Send className="h-4 w-4" /></button>
      </form>
    </div>
  );
}
