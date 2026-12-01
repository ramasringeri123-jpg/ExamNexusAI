import { useState } from "react";

const TYPES = [
  ["university", "University / college semester exam"],
  ["competitive", "Competitive exam (GATE, JEE, UPSC, NEET…)"],
  ["school", "School / board exam"],
  ["certification", "Certification / professional"],
  ["other", "Other"],
];

export default function ExamForm({ initial = {}, onSubmit, submitLabel = "Save", busy }) {
  const [f, setF] = useState({
    name: "", exam_type: "university", university: "", subject: "", course_code: "", exam_date: "", target_year: "", syllabus_text: "", notes: "",
    ...Object.fromEntries(Object.entries(initial).map(([k, v]) => [k, v ?? ""])),
  });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit({ ...f, target_year: f.target_year ? Number(f.target_year) : null });
      }}
      className="grid gap-4 md:grid-cols-2"
    >
      <div className="md:col-span-2"><label className="label">Exam / workspace name *</label>
        <input className="input" required placeholder="e.g. Theory of Computation – Sem 5" value={f.name} onChange={set("name")} /></div>
      <div><label className="label">Exam type</label>
        <select className="input" value={f.exam_type} onChange={set("exam_type")}>{TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></div>
      <div><label className="label">University / board / conducting body</label>
        <input className="input" placeholder="e.g. Anna University, VTU, IIT (GATE)" value={f.university} onChange={set("university")} /></div>
      <div><label className="label">Subject</label><input className="input" placeholder="e.g. Theory of Computation" value={f.subject} onChange={set("subject")} /></div>
      <div><label className="label">Course / paper code</label><input className="input" placeholder="e.g. CS3452" value={f.course_code} onChange={set("course_code")} /></div>
      <div><label className="label">Exam date</label><input className="input" type="date" value={f.exam_date} onChange={set("exam_date")} /></div>
      <div><label className="label">Target year (optional)</label><input className="input" type="number" placeholder="defaults to exam date year" value={f.target_year} onChange={set("target_year")} /></div>
      <div className="md:col-span-2"><label className="label">Syllabus (paste units – improves topic classification)</label>
        <textarea className="input h-36 font-mono text-xs" placeholder={"UNIT I AUTOMATA: Finite automata – DFA – NFA – ε-NFA\nUNIT II REGULAR EXPRESSIONS: Regular expressions – Pumping lemma – Closure properties"} value={f.syllabus_text} onChange={set("syllabus_text")} /></div>
      <div className="md:col-span-2"><label className="label">Other details (exam pattern, instructions…)</label>
        <textarea className="input h-20" placeholder="e.g. Part A 10×2, Part B 5×13, Part C 1×15" value={f.notes} onChange={set("notes")} /></div>
      <div className="md:col-span-2 flex justify-end"><button className="btn-primary" disabled={busy}>{busy ? "Saving…" : submitLabel}</button></div>
    </form>
  );
}
