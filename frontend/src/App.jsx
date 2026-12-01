import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import { Spinner } from "./components/ui";
import AuthPage from "./pages/AuthPage";
import Exams from "./pages/Exams";
import ExamLayout from "./pages/exam/ExamLayout";
import Overview from "./pages/exam/Overview";
import Documents from "./pages/exam/Documents";
import Repeated from "./pages/exam/Repeated";
import Topics from "./pages/exam/Topics";
import Marks from "./pages/exam/Marks";
import Probability from "./pages/exam/Probability";
import AskAI from "./pages/exam/AskAI";
import Research from "./pages/exam/Research";
import StudyPlan from "./pages/exam/StudyPlan";
import ExamSettings from "./pages/exam/ExamSettings";

function Protected({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="grid h-screen place-items-center"><Spinner /></div>;
  return user ? children : <Navigate to="/login" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route path="/" element={<Protected><Exams /></Protected>} />
      <Route path="/exams/:examId" element={<Protected><ExamLayout /></Protected>}>
        <Route index element={<Overview />} />
        <Route path="documents" element={<Documents />} />
        <Route path="repeated" element={<Repeated />} />
        <Route path="topics" element={<Topics />} />
        <Route path="marks" element={<Marks />} />
        <Route path="probability" element={<Probability />} />
        <Route path="ask" element={<AskAI />} />
        <Route path="research" element={<Research />} />
        <Route path="plan" element={<StudyPlan />} />
        <Route path="settings" element={<ExamSettings />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
