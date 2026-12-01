import { useState } from "react";
import { useOutletContext } from "react-router-dom";
import { api, errMsg } from "../../api";
import { Alert, Card } from "../../components/ui";
import ExamForm from "../../components/ExamForm";

export default function ExamSettings() {
  const { exam, reloadExam } = useOutletContext();
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);

  const save = async (body) => {
    setBusy(true);
    setMsg(null);
    try {
      await api.patch(`/exams/${exam.id}`, body);
      await reloadExam();
      setMsg({ kind: "info", text: "Saved. Re-run the analysis to apply syllabus / target-year changes." });
    } catch (e) {
      setMsg({ kind: "error", text: errMsg(e) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div><h1 className="h-page">Exam details</h1><p className="sub">These details drive topic classification, web research queries and the study plan.</p></div>
      {msg && <Alert kind={msg.kind}>{msg.text}</Alert>}
      <Card><ExamForm initial={exam} onSubmit={save} busy={busy} /></Card>
    </div>
  );
}
