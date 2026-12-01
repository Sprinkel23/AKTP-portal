import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Award, CheckCircle2, Clock, FileCheck2, Lock, RefreshCw, Send, ShieldCheck } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";
import QuestionDiagram from "../components/QuestionDiagram";

export default function QuizAttendPage() {
  const { shareCode } = useParams();
  const { user, loginSuccess, logout } = useAuth();
  const [publicInfo, setPublicInfo] = useState(null);
  const [quizMeta, setQuizMeta] = useState(null);
  const [activeAttempt, setActiveAttempt] = useState(null);
  const [answers, setAnswers] = useState({});
  const [resultView, setResultView] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [loginForm, setLoginForm] = useState({ username: "", password: "" });
  const [signingIn, setSigningIn] = useState(false);

  const loadQuizState = async () => {
    setLoading(true);
    setErr("");
    try {
      const pubRes = await api.get(`/api/public/quiz/${shareCode}`);
      setPublicInfo(pubRes.data);
      if (user?.role === "student") {
        const stRes = await api.get(`/api/student/quizzes/by-code/${shareCode}`);
        setQuizMeta(stRes.data);
        const latest = stRes.data.latest_attempt;
        if (latest?.status === "IN_PROGRESS") {
          const started = await api.post(`/api/student/tests/${stRes.data.id}/start`);
          setActiveAttempt(started.data);
        } else if (latest?.status === "EVALUATED" && stRes.data.allow_result_view) {
          try {
            const rv = await api.get(`/api/student/tests/attempts/${latest.id}/result`);
            setResultView(rv.data);
          } catch {}
        }
      }
    } catch (e) {
      setErr(e.response?.data?.detail || "This quiz link is unavailable or has been disabled by the teacher.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQuizState();
  }, [shareCode, user?.role]);

  const handleStudentLogin = async (e) => {
    e.preventDefault();
    setSigningIn(true);
    setErr("");
    try {
      const res = await api.post("/api/auth/login", {
        identifier: loginForm.username.trim(),
        password: loginForm.password,
        portal_role: "student",
      });
      loginSuccess(res.data.access_token, res.data.user);
    } catch (e2) {
      setErr(e2.response?.data?.detail || "Invalid Student ID or Password.");
    } finally {
      setSigningIn(false);
    }
  };

  const handleStartQuiz = async () => {
    if (!quizMeta) return;
    setErr("");
    setMsg("");
    try {
      const res = await api.post(`/api/student/tests/${quizMeta.id}/start`);
      setActiveAttempt(res.data);
      setAnswers({});
      setResultView(null);
    } catch (e) {
      setErr(e.response?.data?.detail || "Unable to start quiz.");
    }
  };

  const handleSubmitQuiz = async () => {
    if (!activeAttempt) return;
    setSubmitting(true);
    setErr("");
    try {
      const payload = {
        answers: activeAttempt.questions.map((q) => ({
          question_id: q.id,
          selected_option_id: answers[q.id]?.selected_option_id || null,
          answer_text: answers[q.id]?.answer_text || null,
        })),
      };
      const res = await api.post(`/api/student/tests/attempts/${activeAttempt.attempt_id}/submit`, payload);
      setMsg(res.data.message);
      setActiveAttempt(null);
      await loadQuizState();
    } catch (e) {
      setErr(e.response?.data?.detail || "Failed to submit quiz.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#EEF2F7] text-slate-800 flex flex-col">
      <div className="bg-[#081B4B] text-white border-b-2 border-[#C9A227] px-4 py-3">
        <div className="max-w-4xl mx-auto flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <img src="/ak-tuition-logo.png" alt="AK Tuition" className="w-10 h-10 object-contain" />
            <div>
              <div className="font-extrabold text-sm sm:text-base tracking-wide">AK TUITION — DIRECT ONLINE QUIZ</div>
              <div className="text-[11px] text-[#E8C547]">
                Quiz Code: {shareCode?.toUpperCase()} {publicInfo ? `• ${publicInfo.subject_name}` : ""}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2 text-xs font-semibold">
            {user?.role === "student" && (
              <Link to="/student" className="px-3 py-1.5 rounded bg-white/10 hover:bg-white/20">
                My Student Portal
              </Link>
            )}
            <Link to="/" className="px-3 py-1.5 rounded bg-[#C9A227] text-[#081B4B] font-bold">
              Portal Home
            </Link>
          </div>
        </div>
      </div>

      <main className="flex-1 max-w-4xl w-full mx-auto px-4 py-6 space-y-5">
        {loading && (
          <div className="bg-white rounded-2xl border p-8 text-center text-sm font-semibold text-slate-600 shadow-sm">
            Loading quiz details...
          </div>
        )}

        {err && (
          <div className="bg-red-50 border border-red-200 text-red-700 rounded-xl px-4 py-3 text-sm font-semibold">
            {err}
          </div>
        )}

        {msg && (
          <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl px-4 py-3 text-sm font-semibold">
            {msg}
          </div>
        )}

        {!loading && publicInfo && (
          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b pb-4">
              <div>
                <span className="inline-flex items-center gap-1 text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-blue-50 text-[#081B4B] border border-blue-200 mb-2">
                  <ShieldCheck className="w-3.5 h-3.5 text-[#C9A227]" /> {publicInfo.class_name} • {publicInfo.subject_name}
                </span>
                <h1 className="text-xl sm:text-2xl font-extrabold text-[#081B4B]">{publicInfo.title}</h1>
                <p className="text-xs text-slate-500 mt-1">Created by {publicInfo.teacher_name}</p>
              </div>
              <div className="flex gap-3 text-xs font-bold">
                <div className="px-3 py-2 rounded-xl bg-slate-50 border text-center">
                  <div className="text-slate-400 text-[10px] uppercase">Questions</div>
                  <div className="text-base text-[#081B4B]">{publicInfo.question_count}</div>
                </div>
                <div className="px-3 py-2 rounded-xl bg-slate-50 border text-center">
                  <div className="text-slate-400 text-[10px] uppercase">Duration</div>
                  <div className="text-base text-[#081B4B]">{publicInfo.duration_minutes}m</div>
                </div>
                <div className="px-3 py-2 rounded-xl bg-amber-50 border border-amber-200 text-center">
                  <div className="text-amber-700 text-[10px] uppercase">Max Marks</div>
                  <div className="text-base text-amber-900">{publicInfo.total_marks}</div>
                </div>
              </div>
            </div>
            {publicInfo.instructions && (
              <div className="mt-4 bg-blue-50/70 border border-blue-200 rounded-xl p-3 text-xs text-slate-700 whitespace-pre-line">
                <strong className="text-[#081B4B]">Instructions:</strong> {publicInfo.instructions}
              </div>
            )}
          </div>
        )}

        {/* Inline Student Sign-In if not logged in as Student */}
        {!loading && publicInfo && user?.role !== "student" && (
          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 max-w-md mx-auto">
            <div className="flex items-center gap-2 text-[#081B4B] font-bold text-base mb-1">
              <Lock className="w-4 h-4 text-[#C9A227]" /> Student Sign-In Required to Attend Quiz
            </div>
            <p className="text-xs text-slate-500 mb-4">
              {user
                ? `You are currently signed in as ${user.username} (${user.role}). Sign out or log in with a Student ID to submit this quiz.`
                : "Sign in with your AK Tuition Student ID (e.g. STU-2026-001) to start answering and send your quiz to your teacher."}
            </p>
            {user && (
              <button
                type="button"
                onClick={logout}
                className="mb-3 w-full py-2 rounded-lg border border-slate-300 text-xs font-bold text-slate-700 hover:bg-slate-50"
              >
                Switch Account (Sign Out)
              </button>
            )}
            <form onSubmit={handleStudentLogin} className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Student Code / Username</label>
                <input
                  required
                  value={loginForm.username}
                  onChange={(e) => setLoginForm({ ...loginForm, username: e.target.value })}
                  placeholder="STU-2026-001"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Password</label>
                <input
                  type="password"
                  required
                  value={loginForm.password}
                  onChange={(e) => setLoginForm({ ...loginForm, password: e.target.value })}
                  placeholder="Enter password"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={signingIn}
                className="w-full py-2.5 rounded-xl bg-[#081B4B] hover:bg-blue-900 text-white text-sm font-bold disabled:opacity-60"
              >
                {signingIn ? "Signing In..." : "Sign In & Attend Quiz"}
              </button>
            </form>
          </div>
        )}

        {/* Active Quiz Question Runner */}
        {!loading && user?.role === "student" && activeAttempt && (
          <div className="bg-white rounded-2xl border-2 border-[#081B4B] shadow-md p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b pb-3">
              <div className="font-bold text-[#081B4B] flex items-center gap-2">
                <Clock className="w-4 h-4 text-[#C9A227]" /> Answering Quiz • Duration: {activeAttempt.duration_minutes} mins
              </div>
              <span className="text-xs font-bold text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded-full border border-emerald-200">
                Attempt #{activeAttempt.attempt_id}
              </span>
            </div>

            {activeAttempt.questions.map((q, idx) => (
              <div key={q.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50/60 space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div className="font-bold text-sm text-[#081B4B]">
                    Q{idx + 1}. {q.question_text}
                  </div>
                  <span className="text-[11px] font-bold text-slate-500 whitespace-nowrap">[{q.marks} Marks]</span>
                </div>
                <QuestionDiagram spec={q.diagram_spec} />

                {q.question_type === "MCQ" && (
                  <div className="grid sm:grid-cols-2 gap-2">
                    {q.options.map((opt) => (
                      <label
                        key={opt.id}
                        className={`flex items-center gap-2.5 p-2.5 rounded-lg border cursor-pointer text-xs sm:text-sm transition ${
                          answers[q.id]?.selected_option_id === opt.id
                            ? "bg-blue-50 border-[#081B4B] font-semibold text-[#081B4B]"
                            : "bg-white border-slate-200 hover:bg-slate-50"
                        }`}
                      >
                        <input
                          type="radio"
                          name={`q_${q.id}`}
                          checked={answers[q.id]?.selected_option_id === opt.id}
                          onChange={() =>
                            setAnswers({
                              ...answers,
                              [q.id]: { ...answers[q.id], selected_option_id: opt.id },
                            })
                          }
                        />
                        <span>
                          <strong>{opt.option_label}.</strong> {opt.option_text}
                        </span>
                      </label>
                    ))}
                  </div>
                )}

                {q.question_type !== "MCQ" && (
                  <textarea
                    rows={q.question_type === "FILL_IN_BLANK" ? 1 : 3}
                    placeholder="Write your clear answer here..."
                    value={answers[q.id]?.answer_text || ""}
                    onChange={(e) =>
                      setAnswers({
                        ...answers,
                        [q.id]: { ...answers[q.id], answer_text: e.target.value },
                      })
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white outline-none focus:border-[#081B4B]"
                  />
                )}
              </div>
            ))}

            <button
              type="button"
              disabled={submitting}
              onClick={handleSubmitQuiz}
              className="w-full py-3 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-sm inline-flex items-center justify-center gap-2 shadow"
            >
              <Send className="w-4 h-4" />
              {submitting ? "Submitting Quiz..." : "Submit Quiz to Teacher for Verification"}
            </button>
          </div>
        )}

        {/* Start / Submitted Status Card when Student logged in & not actively answering */}
        {!loading && user?.role === "student" && quizMeta && !activeAttempt && (
          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
            {!quizMeta.latest_attempt && (
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h3 className="font-bold text-base text-[#081B4B]">Ready to Attend Quiz?</h3>
                  <p className="text-xs text-slate-500">
                    Your responses are sent directly to your teacher, who verifies and publishes your official scorecard.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={handleStartQuiz}
                  className="px-6 py-2.5 rounded-xl bg-[#081B4B] hover:bg-blue-900 text-white text-sm font-bold shadow"
                >
                  Start Quiz Now
                </button>
              </div>
            )}

            {quizMeta.latest_attempt?.status === "SUBMITTED" && (
              <div className="flex flex-wrap items-center justify-between gap-4 bg-amber-50 border border-amber-200 rounded-xl p-4">
                <div className="flex items-start gap-3">
                  <FileCheck2 className="w-6 h-6 text-amber-600 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-bold text-sm text-amber-900">
                      Quiz Sent to Teacher — Pending Verification & Publishing
                    </div>
                    <p className="text-xs text-amber-800 mt-0.5">
                      Your teacher is reviewing your answers. Once verified & published, your score and feedback will appear here.
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={loadQuizState}
                  className="px-3.5 py-2 rounded-lg bg-white border border-amber-300 text-amber-900 text-xs font-bold inline-flex items-center gap-1.5"
                >
                  <RefreshCw className="w-3.5 h-3.5" /> Check Status
                </button>
              </div>
            )}

            {quizMeta.latest_attempt?.status === "EVALUATED" && !quizMeta.allow_result_view && (
              <div className="bg-blue-50 border border-blue-200 rounded-xl p-4 text-xs text-[#081B4B] font-semibold">
                Quiz evaluated by teacher. Waiting for teacher to publish results for students.
              </div>
            )}
          </div>
        )}

        {/* Verified & Published Quiz Scorecard */}
        {resultView && (
          <div className="bg-white rounded-2xl border-2 border-emerald-500 shadow-md p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-3">
              <div>
                <div className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-700 bg-emerald-50 px-2.5 py-0.5 rounded-full border border-emerald-200 mb-1">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Verified & Published by Teacher
                </div>
                <h2 className="text-lg font-extrabold text-[#081B4B]">{resultView.title} — Official Quiz Scorecard</h2>
                {resultView.teacher_feedback && (
                  <p className="text-xs text-slate-600 mt-1">
                    <strong>Teacher Remarks:</strong> {resultView.teacher_feedback}
                  </p>
                )}
              </div>
              <div className="bg-emerald-600 text-white px-4 py-2.5 rounded-xl text-center">
                <div className="text-[10px] uppercase font-bold opacity-85">Verified Score</div>
                <div className="text-xl font-extrabold flex items-center gap-1">
                  <Award className="w-5 h-5" /> {resultView.total_score} / {resultView.max_score}
                </div>
              </div>
            </div>

            <div className="space-y-2.5">
              {resultView.answers.map((a, idx) => (
                <div key={idx} className="p-3.5 rounded-xl border bg-slate-50 text-xs sm:text-sm space-y-1">
                  <div className="flex justify-between font-bold text-[#081B4B]">
                    <span>Q{idx + 1}. {a.question_text}</span>
                    <span className="text-emerald-700">{a.marks_awarded ?? 0} / {a.max_marks}</span>
                  </div>
                  <div className="text-slate-700">
                    <strong>Your Answer:</strong> {a.answer_text || (a.is_correct ? "Correct Option" : "Answered")}
                  </div>
                  {a.correct_answer && (
                    <div className="text-emerald-700">
                      <strong>Model Answer:</strong> {a.correct_answer}
                    </div>
                  )}
                  {a.explanation && (
                    <div className="text-slate-600">
                      <strong>Answer Scheme / Explanation:</strong> {a.explanation}
                    </div>
                  )}
                  {a.teacher_comment && (
                    <div className="text-blue-800">
                      <strong>Teacher Comment:</strong> {a.teacher_comment}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
