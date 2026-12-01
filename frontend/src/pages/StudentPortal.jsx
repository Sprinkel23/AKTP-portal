import React, { useEffect, useState } from "react";
import {
  LayoutDashboard,
  User,
  Calendar,
  Award,
  ClipboardCheck,
  IndianRupee,
  Laptop,
  Download,
  Clock,
  RefreshCw,
} from "lucide-react";
import PortalLayout from "../components/PortalLayout";
import QuestionDiagram from "../components/QuestionDiagram";
import MarksCardModal from "../components/MarksCardModal";
import api, { downloadAuthorizedFile, openAssetViewer, openAuthorizedPdf, resolveAssetUrl } from "../api/client";

export default function StudentPortal() {
  const [tab, setTab] = useState("dashboard");
  const [dash, setDash] = useState(null);
  const [attendance, setAttendance] = useState(null);
  const [exams, setExams] = useState([]);
  const [results, setResults] = useState([]);
  const [tests, setTests] = useState([]);
  const [revals, setRevals] = useState([]);
  const [certificates, setCertificates] = useState([]);
  const [revalForm, setRevalForm] = useState({
    examination_id: "",
    subject_id: "",
    request_type: "REVALUATION",
    expected_marks: "",
    reason: "",
  });
  const [activeMarksCard, setActiveMarksCard] = useState(null);

  // Online Test Runner state
  const [activeTest, setActiveTest] = useState(null);
  const [currentQIdx, setCurrentQIdx] = useState(0);
  const [answersMap, setAnswersMap] = useState({});
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [testResult, setTestResult] = useState(null);
  const [toast, setToast] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  const loadAll = async () => {
    setLoading(true);
    setLoadError("");
    const safe = (promise, fallback) =>
      promise.catch((err) => {
        console.error("StudentPortal load error:", err);
        return { data: fallback, __failed: err?.response?.data?.detail || err?.message || "Network error" };
      });
    try {
      const [d, a, e, r, t, rv, cr] = await Promise.all([
        safe(api.get("/api/student/dashboard"), null),
        safe(api.get("/api/student/attendance"), null),
        safe(api.get("/api/student/examinations"), []),
        safe(api.get("/api/student/results"), []),
        safe(api.get("/api/student/tests"), []),
        safe(api.get("/api/student/revaluations"), []),
        safe(api.get("/api/student/certificates"), []),
      ]);
      if (d.data) setDash(d.data);
      if (a.data) setAttendance(a.data);
      setExams(Array.isArray(e.data) ? e.data : []);
      const resList = Array.isArray(r.data) ? r.data : [];
      setResults(resList);
      setTests(Array.isArray(t.data) ? t.data : []);
      setRevals(Array.isArray(rv.data) ? rv.data : []);
      setCertificates(Array.isArray(cr.data) ? cr.data : []);
      if (r.__failed) {
        setLoadError(`Could not load examination results (${r.__failed}). Please click Refresh Results.`);
      } else if (d.__failed) {
        setLoadError(`Could not load student profile (${d.__failed}).`);
      }
      if (resList.length && !revalForm.examination_id) {
        setRevalForm((prev) => ({
          ...prev,
          examination_id: String(resList[0].examination_id),
          subject_id: resList[0].subjects?.[0]?.subject_id ? String(resList[0].subjects[0].subject_id) : "",
        }));
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  useEffect(() => {
    if (!activeTest || secondsLeft <= 0) return;
    const timer = setInterval(() => {
      setSecondsLeft((s) => (s > 0 ? s - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [activeTest, secondsLeft]);

  const startTest = async (paperId) => {
    try {
      const res = await api.post(`/api/student/tests/${paperId}/start`);
      setActiveTest(res.data);
      setCurrentQIdx(0);
      setAnswersMap({});
      setSecondsLeft(res.data.duration_minutes * 60);
      setTestResult(null);
    } catch (err) {
      setToast(err.response?.data?.detail || "Could not start test.");
    }
  };

  const submitTest = async () => {
    if (!activeTest) return;
    try {
      const answers = activeTest.questions.map((q) => ({
        question_id: q.id,
        selected_option_id: answersMap[q.id]?.selected_option_id || null,
        answer_text: answersMap[q.id]?.answer_text || null,
      }));
      const res = await api.post(`/api/student/tests/attempts/${activeTest.attempt_id}/submit`, { answers });
      setToast(res.data.message);
      setActiveTest(null);
      loadAll();
    } catch (err) {
      setToast(err.response?.data?.detail || "Submission failed.");
    }
  };

  const navItems = [
    { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { id: "profile", label: "My Profile", icon: User },
    { id: "exams", label: "Exam Timetable", icon: Calendar },
    { id: "tests", label: "Practice Tests", icon: Laptop },
    { id: "results", label: "Published Results", icon: Award },
    { id: "certificates", label: "My Certificates", icon: Award, badge: certificates.length },
    { id: "revaluations", label: "Re-Totalling / Scanned Copy", icon: RefreshCw, badge: revals.length },
    { id: "attendance", label: "Attendance & Absent Dates", icon: ClipboardCheck },
  ];

  const p = dash?.profile;

  return (
    <PortalLayout
      title="Student Portal"
      subtitle={p ? `${p.student_name} (${p.student_code}) • ${p.class_name} (${p.section})` : "AKTP Student Workspace"}
      navItems={navItems}
      activeTab={tab}
      onSelectTab={setTab}
    >
      {toast && <div className="mb-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-sm text-emerald-800 font-medium">{toast}</div>}
      {loadError && (
        <div className="mb-4 p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800 font-bold flex items-center justify-between gap-3">
          <span>{loadError}</span>
          <button type="button" onClick={loadAll} className="px-3 py-1 rounded bg-red-700 text-white">Refresh Results</button>
        </div>
      )}

      {/* DASHBOARD */}
      {tab === "dashboard" && dash && (
        <div className="space-y-6">
          <div className="bg-gradient-to-r from-navy-900 to-royal-700 rounded-2xl p-6 text-white flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              {p.photo_path ? (
                <img src={resolveAssetUrl(p.photo_path)} alt={p.student_name} className="w-16 h-16 rounded-full object-cover border-2 border-gold-400" />
              ) : (
                <div className="w-16 h-16 rounded-full bg-gold-500 text-navy-950 font-extrabold text-xl flex items-center justify-center">
                  {p.student_name.slice(0, 2).toUpperCase()}
                </div>
              )}
              <div>
                <div className="text-xs font-bold text-gold-400 uppercase">{p.student_code} • {p.class_name} ({p.section})</div>
                <h2 className="text-2xl font-bold">{p.student_name}</h2>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4 text-center">
              <div className="bg-white/10 rounded-xl px-4 py-2">
                <div className="text-xs text-blue-200">Attendance</div>
                <div className="text-xl font-extrabold text-gold-300">{dash.attendance_summary.attendance_percentage}%</div>
              </div>
              <div className="bg-white/10 rounded-xl px-4 py-2">
                <div className="text-xs text-blue-200">Upcoming Exams</div>
                <div className="text-xl font-extrabold">{dash.upcoming_examinations.length}</div>
              </div>
            </div>
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-white rounded-2xl p-5 shadow-sm border">
              <h3 className="font-bold text-navy-900 mb-3">Recent Published Results</h3>
              {dash.recent_published_results.length === 0 ? (
                <p className="text-sm text-slate-500">No published results yet.</p>
              ) : (
                <div className="space-y-2 text-sm">
                  {dash.recent_published_results.map((r) => (
                    <div key={r.id} className="p-3 rounded-xl bg-blue-50/70 flex justify-between">
                      <span>{r.examination_name} — <strong>{r.subject_name}</strong></span>
                      <span className="font-bold text-navy-900">{r.marks_obtained}/{r.max_marks} ({r.grade})</span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="bg-white rounded-2xl p-5 shadow-sm border">
              <h3 className="font-bold text-navy-900 mb-3">Latest Announcements</h3>
              <div className="space-y-2 text-sm">
                {dash.announcements.map((a) => (
                  <div key={a.id} className="p-3 rounded-xl bg-slate-50 border">
                    <div className="font-bold text-navy-900">{a.title}</div>
                    <div className="text-xs text-slate-600 mt-0.5">{a.content}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* PROFILE */}
      {tab === "profile" && p && (
        <div className="bg-white rounded-2xl p-6 shadow-sm border max-w-2xl space-y-3 text-sm">
          <h3 className="font-bold text-lg text-navy-900">Student Profile</h3>
          <div className="grid sm:grid-cols-2 gap-3">
            <div><strong>Student ID:</strong> {p.student_code}</div>
            <div><strong>Full Name:</strong> {p.student_name}</div>
            <div><strong>Class & Section:</strong> {p.class_name} ({p.section})</div>
            <div><strong>Date of Birth:</strong> {p.date_of_birth || "-"}</div>
            <div><strong>Parent Name:</strong> {p.parent_name}</div>
            <div><strong>Parent Phone:</strong> {p.parent_phone}</div>
            <div className="sm:col-span-2"><strong>Address:</strong> {p.address || "-"}</div>
          </div>
        </div>
      )}

      {/* EXAMS */}
      {tab === "exams" && (
        <div className="space-y-4">
          {exams.map((ex) => (
            <div key={ex.id} className="bg-white rounded-2xl p-5 shadow-sm border space-y-3">
              <div className="flex flex-wrap justify-between items-center gap-2">
                <div>
                  <h4 className="font-bold text-navy-900 text-lg">{ex.name}</h4>
                  <div className="text-xs text-slate-500">{ex.start_date} to {ex.end_date}</div>
                </div>
                <button
                  onClick={() => downloadAuthorizedFile(`/api/student/examinations/${ex.id}/timetable-pdf`, `AK_Timetable_${ex.id}.pdf`)}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-navy-900 text-white text-xs font-semibold"
                >
                  <Download className="w-4 h-4" /> Download Timetable PDF
                </button>
              </div>
              <div className="grid sm:grid-cols-3 gap-2 text-xs">
                {ex.subjects.map((s, idx) => (
                  <div key={idx} className="p-3 rounded-xl bg-blue-50/70 border border-blue-100">
                    <div className="font-bold text-navy-900">{s.subject_name}</div>
                    <div>{s.exam_date} • {s.start_time}</div>
                    <div>Max Marks: {s.max_marks} ({s.duration_minutes} mins)</div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ONLINE PRACTICE TESTS */}
      {tab === "tests" && (
        <div className="space-y-6">
          {activeTest ? (
            <div className="bg-white rounded-2xl p-6 shadow-md border space-y-5">
              <div className="flex flex-wrap justify-between items-center gap-3 pb-4 border-b">
                <div>
                  <h3 className="font-bold text-navy-900 text-lg">{activeTest.title}</h3>
                  <p className="text-xs text-slate-500">{activeTest.instructions}</p>
                </div>
                <div className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-navy-900 text-gold-400 font-mono font-bold text-sm">
                  <Clock className="w-4 h-4" />
                  {Math.floor(secondsLeft / 60)}:{String(secondsLeft % 60).padStart(2, "0")}
                </div>
              </div>

              {/* Question Navigation Pills */}
              <div className="flex flex-wrap gap-2">
                {activeTest.questions.map((q, idx) => (
                  <button
                    key={q.id}
                    onClick={() => setCurrentQIdx(idx)}
                    className={`w-9 h-9 rounded-lg text-xs font-bold border ${
                      currentQIdx === idx
                        ? "bg-royal-600 text-white"
                        : answersMap[q.id]
                        ? "bg-emerald-100 text-emerald-800 border-emerald-300"
                        : "bg-slate-50"
                    }`}
                  >
                    Q{idx + 1}
                  </button>
                ))}
              </div>

              {activeTest.questions[currentQIdx] && (() => {
                const q = activeTest.questions[currentQIdx];
                return (
                  <div className="p-5 rounded-2xl bg-blue-50/50 border space-y-4">
                    <div className="flex justify-between text-xs font-bold text-royal-700">
                      <span>Question {currentQIdx + 1} of {activeTest.questions.length} ({q.question_type})</span>
                      <span>{q.marks} Marks</span>
                    </div>
                    <div className="font-semibold text-navy-900 text-base">{q.question_text}</div>
                    <QuestionDiagram spec={q.diagram_spec} />

                    {q.question_type === "MCQ" ? (
                      <div className="space-y-2">
                        {q.options.map((opt) => (
                          <label
                            key={opt.id}
                            className={`flex items-center gap-3 p-3 rounded-xl border cursor-pointer bg-white ${
                              answersMap[q.id]?.selected_option_id === opt.id ? "border-royal-600 ring-2 ring-royal-500/20" : ""
                            }`}
                          >
                            <input
                              type="radio"
                              name={`q-${q.id}`}
                              checked={answersMap[q.id]?.selected_option_id === opt.id}
                              onChange={() =>
                                setAnswersMap({ ...answersMap, [q.id]: { selected_option_id: opt.id, answer_text: opt.option_label } })
                              }
                            />
                            <span className="text-sm">({opt.option_label}) {opt.option_text}</span>
                          </label>
                        ))}
                      </div>
                    ) : (
                      <textarea
                        rows={4}
                        value={answersMap[q.id]?.answer_text || ""}
                        onChange={(e) => setAnswersMap({ ...answersMap, [q.id]: { answer_text: e.target.value } })}
                        placeholder="Type your answer here..."
                        className="w-full rounded-xl border p-3 text-sm bg-white"
                      />
                    )}
                  </div>
                );
              })()}

              <div className="flex justify-between">
                <button
                  disabled={currentQIdx === 0}
                  onClick={() => setCurrentQIdx((i) => Math.max(0, i - 1))}
                  className="px-4 py-2 rounded-xl border text-sm font-semibold disabled:opacity-40"
                >
                  Previous
                </button>
                <div className="flex gap-2">
                  {currentQIdx < activeTest.questions.length - 1 && (
                    <button
                      onClick={() => setCurrentQIdx((i) => i + 1)}
                      className="px-4 py-2 rounded-xl bg-royal-600 text-white text-sm font-semibold"
                    >
                      Next
                    </button>
                  )}
                  <button onClick={submitTest} className="px-6 py-2 rounded-xl bg-emerald-700 text-white text-sm font-bold">
                    Submit Test
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="grid sm:grid-cols-2 gap-4">
              {tests.map((t) => (
                <div key={t.id} className="bg-white rounded-2xl p-5 shadow-sm border flex flex-col justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-bold text-royal-600">{t.subject_name}</span>
                      {t.share_code && t.quiz_link_enabled && (
                        <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                          Quiz Link: {t.share_code}
                        </span>
                      )}
                    </div>
                    <h4 className="font-bold text-navy-900 text-lg mt-0.5">{t.title}</h4>
                    <p className="text-xs text-slate-500 mt-1">{t.question_count} Questions • {t.total_marks} Marks • {t.duration_minutes} mins</p>
                    {t.instructions && <p className="text-xs text-slate-600 mt-2">{t.instructions}</p>}
                  </div>
                  <div className="flex flex-wrap gap-2 pt-2">
                    <button onClick={() => startTest(t.id)} className="px-4 py-2 rounded-xl bg-navy-900 text-white text-xs font-bold">
                      Start Quiz / Practice Test
                    </button>
                    {t.quiz_url && t.quiz_link_enabled && (
                      <a
                        href={t.quiz_url}
                        className="px-3.5 py-2 rounded-xl border border-emerald-300 bg-emerald-50 text-emerald-800 text-xs font-bold"
                      >
                        Direct Quiz Link ↗
                      </a>
                    )}
                    {t.latest_attempt && t.latest_attempt.status === "EVALUATED" && t.allow_result_view && (
                      <button
                        onClick={async () => {
                          const res = await api.get(`/api/student/tests/attempts/${t.latest_attempt.id}/result`);
                          setTestResult(res.data);
                        }}
                        className="px-4 py-2 rounded-xl bg-blue-50 text-royal-700 text-xs font-bold border border-blue-200"
                      >
                        Verified Score ({t.latest_attempt.total_score}/{t.latest_attempt.max_score})
                      </button>
                    )}
                    {t.latest_attempt && t.latest_attempt.status === "SUBMITTED" && (
                      <span className="px-3 py-2 rounded-xl bg-amber-50 text-amber-800 text-xs font-semibold border border-amber-200">
                        Sent to Teacher • Awaiting Verification &amp; Publish
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          {testResult && (
            <div className="bg-white rounded-2xl p-5 shadow-sm border space-y-3">
              <h4 className="font-bold text-navy-900">Test Evaluation — {testResult.title} ({testResult.total_score}/{testResult.max_score})</h4>
              <div className="space-y-2 text-xs">
                {testResult.answers.map((a, i) => (
                  <div key={i} className="p-3 rounded-xl bg-slate-50 border">
                    <div className="font-bold">{a.question_text}</div>
                    <div>Your Answer: {a.answer_text || "-"} | Awarded: <strong>{a.marks_awarded ?? "Pending"} / {a.max_marks}</strong></div>
                    {a.correct_answer && <div className="text-emerald-700">Correct Answer: {a.correct_answer}</div>}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* PUBLISHED RESULTS & OFFICIAL MARKS CARD */}
      {tab === "results" && (
        <div className="space-y-4">
          <div className="bg-white rounded-2xl p-4 border flex flex-wrap items-center justify-between gap-2">
            <div className="text-sm font-bold text-navy-900">Published Examination Results ({results.length})</div>
            <button type="button" onClick={loadAll} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-50 text-royal-700 text-xs font-bold">
              <RefreshCw className="w-3.5 h-3.5" /> {loading ? "Loading..." : "Refresh Results"}
            </button>
          </div>
          {(dash?.pending_exam_names || []).length > 0 && (
            <div className="bg-amber-50 border border-amber-300 rounded-2xl p-4 text-xs text-amber-950 font-semibold">
              Awaiting Administrator Publishing: Marks entered for <strong>{dash.pending_exam_names.join(", ")}</strong>. Results will appear here immediately once published by Admin.
            </div>
          )}
          {loading ? (
            <div className="bg-white rounded-2xl p-8 text-center text-slate-500 border">
              Loading your published examination results...
            </div>
          ) : results.length === 0 ? (
            <div className="bg-white rounded-2xl p-8 text-center text-slate-500 border">
              No published examination results available yet. Results appear here once approved by the Administrator.
            </div>
          ) : (
            results.map((res) => (
              <div key={res.examination_id} className="bg-white rounded-2xl p-5 shadow-sm border flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h4 className="font-bold text-navy-900 text-lg">{res.examination_name}</h4>
                  <p className="text-xs text-slate-600">
                    Total: {res.total_obtained} / {res.total_max} ({res.percentage}%) • Grade: <strong>{res.overall_grade}</strong>
                    {res.class_rank ? <> • Class Rank: <strong className="text-royal-700">#{res.class_rank} / {res.class_total_students}</strong></> : null}
                    {" "}• Status: <strong className="text-emerald-700">{res.result_status}</strong>
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() => setActiveMarksCard(res)}
                    className="px-4 py-2 rounded-xl bg-navy-900 text-gold-400 text-xs font-bold"
                  >
                    View Official Marks Card
                  </button>
                  <button
                    onClick={() => openAuthorizedPdf(`/api/student/results/${res.examination_id}/marks-card-pdf`, `AK_MarksCard_${res.student_code}_Exam${res.examination_id}.pdf`)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-royal-600 text-white text-xs font-bold"
                  >
                    <Download className="w-4 h-4" /> Open / Download PDF
                  </button>
                  <button
                    onClick={() => {
                      setRevalForm({
                        examination_id: String(res.examination_id),
                        subject_id: res.subjects?.[0]?.subject_id ? String(res.subjects[0].subject_id) : "",
                        request_type: "RE_TOTALLING",
                        expected_marks: "",
                        reason: "",
                      });
                      setTab("revaluations");
                    }}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-amber-500 text-amber-800 bg-amber-50 text-xs font-bold"
                  >
                    <RefreshCw className="w-3.5 h-3.5" /> Re-Totalling / Revaluation / Scanned Copy
                  </button>
                </div>
                {revals.filter((rv) => Number(rv.examination_id) === Number(res.examination_id)).map((rv) => (
                  <div key={rv.id} className={`w-full mt-2 p-3 rounded-xl border text-xs flex flex-wrap items-center justify-between gap-2 ${
                    rv.status === "APPROVED"
                      ? "bg-emerald-50 border-emerald-300 text-emerald-900"
                      : rv.status === "REJECTED"
                      ? "bg-red-50 border-red-200 text-red-800"
                      : "bg-amber-50 border-amber-300 text-amber-900"
                  }`}>
                    <div>
                      <strong>{rv.subject_name} • {rv.request_type.replace(/_/g, " ")}:</strong>{" "}
                      {rv.status === "PENDING"
                        ? "Under Review — Re-Totalling / Revaluation result coming soon. We will notify you once updated!"
                        : rv.status === "APPROVED"
                        ? `Updated Result Published${rv.updated_marks != null ? ` (${rv.updated_marks} Marks)` : ""}!${rv.reviewer_remarks ? ` Note: ${rv.reviewer_remarks}` : ""}`
                        : `Reviewed (${rv.reviewer_remarks || "No change"})`}
                    </div>
                    {rv.scanned_copy_path && (
                      <button
                        type="button"
                        onClick={() => openAssetViewer(rv.scanned_copy_path, `Scanned_Answer_Script_${rv.subject_name}_${rv.id}`)}
                        className="px-3 py-1 rounded-lg bg-[#0A2463] text-white font-bold"
                      >
                        View Scanned Answer Script
                      </button>
                    )}
                  </div>
                ))}
              </div>
            ))
          )}
        </div>
      )}

      {/* STUDENT CERTIFICATES */}
      {tab === "certificates" && (
        <div className="space-y-4">
          <div className="bg-white rounded-2xl p-5 shadow-sm border">
            <h3 className="font-bold text-navy-900 text-lg">Published Official Certificates</h3>
            <p className="text-xs text-slate-600">
              Official Course Completion, Highest Scoring, and Good Attendance certificates approved by Administrator with AK Seal &amp; QR verification.
            </p>
          </div>
          {certificates.length === 0 ? (
            <div className="bg-white rounded-2xl p-8 text-center text-slate-500 border">
              No published certificates yet. Certificates appear here once approved and published by the Administrator.
            </div>
          ) : (
            certificates.map((c) => (
              <div key={c.id} className="bg-white rounded-2xl p-5 shadow-sm border flex flex-wrap items-center justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-mono font-bold px-2 py-0.5 rounded bg-navy-900 text-gold-400">{c.certificate_code}</span>
                    <span className="text-xs font-bold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800">{c.certificate_type.replace(/_/g, " ")}</span>
                  </div>
                  <h4 className="font-bold text-navy-900 text-lg mt-1">{c.title}</h4>
                  <p className="text-xs text-slate-600">
                    {c.class_name || ""} {c.score_or_attendance ? `• ${c.score_or_attendance}` : ""} {c.award_date ? `• Awarded on ${c.award_date}` : ""}
                  </p>
                  {c.achievement_details && <p className="text-xs text-slate-500 mt-1">{c.achievement_details}</p>}
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => openAuthorizedPdf(`/api/student/certificates/${c.id}/pdf`, `AK_Certificate_${c.certificate_code}.pdf`)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-navy-900 text-white text-xs font-bold"
                  >
                    <Download className="w-4 h-4 text-gold-400" /> Open / Download Certificate PDF
                  </button>
                  <a
                    href={`/verify?cert=${encodeURIComponent(c.certificate_code)}`}
                    target="_blank"
                    rel="noreferrer"
                    className="px-4 py-2 rounded-xl border border-emerald-600 text-emerald-700 text-xs font-bold"
                  >
                    QR Verify Page
                  </a>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* RE-ENTRY & REVALUATION REQUESTS */}
      {tab === "revaluations" && (
        <div className="space-y-6">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                const examObj = results.find((x) => String(x.examination_id) === String(revalForm.examination_id));
                const subjObj = (examObj?.subjects || []).find((s) => String(s.subject_id) === String(revalForm.subject_id));
                const res = await api.post("/api/student/revaluations", {
                  examination_id: Number(revalForm.examination_id),
                  subject_id: revalForm.subject_id ? Number(revalForm.subject_id) : null,
                  subject_name: subjObj?.subject || null,
                  request_type: revalForm.request_type,
                  expected_marks: revalForm.expected_marks !== "" ? Number(revalForm.expected_marks) : null,
                  reason: revalForm.reason.trim(),
                });
                setToast(res.data.message);
                setRevalForm({ ...revalForm, expected_marks: "", reason: "" });
                loadAll();
              } catch (err) {
                setToast(err.response?.data?.detail || "Could not submit request.");
              }
            }}
            className="bg-white rounded-2xl p-5 shadow-sm border space-y-4"
          >
            <div>
              <h3 className="font-bold text-navy-900 text-lg">Re-Totalling, Revaluation, Marks Re-Entry &amp; Scanned Answer Script</h3>
              <p className="text-xs text-slate-500">Apply for Paper Revaluation, Re-Totalling, Marks Re-Entry, or Scanned Copy of Answer Script. Once submitted, your updated result notice (<strong>Result coming soon — will notify</strong>) appears live below and updates as soon as reviewed.</p>
            </div>
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-sm">
              <select
                required
                value={revalForm.examination_id}
                onChange={(e) => {
                  const ex = results.find((x) => String(x.examination_id) === String(e.target.value));
                  setRevalForm({
                    ...revalForm,
                    examination_id: e.target.value,
                    subject_id: ex?.subjects?.[0]?.subject_id ? String(ex.subjects[0].subject_id) : "",
                  });
                }}
                className="rounded-lg border px-3 py-2"
              >
                <option value="">Select Published Exam</option>
                {results.map((r) => (
                  <option key={r.examination_id} value={r.examination_id}>{r.examination_name}</option>
                ))}
              </select>

              <select
                value={revalForm.subject_id}
                onChange={(e) => setRevalForm({ ...revalForm, subject_id: e.target.value })}
                className="rounded-lg border px-3 py-2"
              >
                <option value="">All / Select Subject</option>
                {(results.find((r) => String(r.examination_id) === String(revalForm.examination_id))?.subjects || []).map((s, idx) => (
                  <option key={s.subject_id || idx} value={s.subject_id || ""}>
                    {s.subject} ({s.marks_obtained}/{s.max_marks})
                  </option>
                ))}
              </select>

              <select
                value={revalForm.request_type}
                onChange={(e) => setRevalForm({ ...revalForm, request_type: e.target.value })}
                className="rounded-lg border px-3 py-2"
              >
                <option value="REVALUATION">Paper Revaluation</option>
                <option value="RE_TOTALLING">Re-Totalling / Marks Counting</option>
                <option value="RE_ENTRY">Marks Re-Entry Correction</option>
                <option value="SCANNED_COPY">Scanned Copy of Answer Script</option>
              </select>

              <input
                type="number"
                min="0"
                step="0.5"
                placeholder="Expected Marks (optional)"
                value={revalForm.expected_marks}
                onChange={(e) => setRevalForm({ ...revalForm, expected_marks: e.target.value })}
                className="rounded-lg border px-3 py-2"
              />

              <textarea
                required
                rows={2}
                placeholder="Describe question numbers / totalling issue / revaluation reason *"
                value={revalForm.reason}
                onChange={(e) => setRevalForm({ ...revalForm, reason: e.target.value })}
                className="sm:col-span-2 lg:col-span-4 rounded-lg border px-3 py-2"
              />
            </div>
            <button type="submit" disabled={!results.length} className="px-6 py-2.5 rounded-xl bg-navy-900 hover:bg-royal-600 text-white text-sm font-bold disabled:opacity-50">
              Submit Re-Entry / Revaluation Request
            </button>
          </form>

          {revals.some((r) => r.status === "PENDING") && (
            <div className="bg-amber-50 border border-amber-300 rounded-2xl p-4 text-xs text-amber-950 font-semibold">
              Re-Totalling / Revaluation / Scanned Copy Updates: Your submitted request is being checked — <strong>Revaluation Result Coming Soon (we will notify you via WhatsApp / SMS once updated!)</strong>.
            </div>
          )}

          <div className="bg-white rounded-2xl p-5 shadow-sm border overflow-x-auto">
            <h3 className="font-bold text-navy-900 text-base mb-3">My Re-Totalling, Revaluation &amp; Scanned Copy Status</h3>
            <table className="w-full text-xs">
              <thead className="bg-navy-900 text-white">
                <tr>
                  <th className="p-2.5 text-left">Exam &amp; Subject</th>
                  <th className="p-2.5 text-center">Type</th>
                  <th className="p-2.5 text-center">Current / Expected</th>
                  <th className="p-2.5 text-left">Reason &amp; Scanned Script</th>
                  <th className="p-2.5 text-center">Result / Notification Status</th>
                </tr>
              </thead>
              <tbody>
                {revals.map((rv) => (
                  <tr key={rv.id} className="border-t">
                    <td className="p-2.5">
                      <div className="font-bold text-navy-900">{rv.exam_name}</div>
                      <div className="text-slate-600">{rv.subject_name}</div>
                    </td>
                    <td className="p-2.5 text-center font-semibold">{rv.request_type.replace(/_/g, " ")}</td>
                    <td className="p-2.5 text-center">{rv.current_marks ?? "-"} / {rv.expected_marks ?? "-"}</td>
                    <td className="p-2.5 space-y-1">
                      <div>{rv.reason}</div>
                      {rv.reviewer_remarks && <div className="text-emerald-700 font-semibold">Reviewer: {rv.reviewer_remarks}</div>}
                      {rv.scanned_copy_path && (
                        <button
                          type="button"
                          onClick={() => openAssetViewer(rv.scanned_copy_path, `Scanned_Script_${rv.subject_name}_${rv.id}`)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-navy-900 text-white font-bold text-[11px]"
                        >
                          <Download className="w-3 h-3" /> View / Download Scanned Script
                        </button>
                      )}
                    </td>
                    <td className="p-2.5 text-center">
                      <span className={`px-2 py-0.5 rounded-full font-bold text-[10px] ${
                        rv.status === "APPROVED" ? "bg-emerald-100 text-emerald-800" : rv.status === "REJECTED" ? "bg-red-100 text-red-700" : "bg-amber-100 text-amber-800"
                      }`}>
                        {rv.status === "PENDING"
                          ? "RESULT COMING SOON • WILL NOTIFY"
                          : `${rv.status}${rv.updated_marks != null ? ` • Updated: ${rv.updated_marks}` : ""}`}
                      </span>
                    </td>
                  </tr>
                ))}
                {revals.length === 0 && (
                  <tr><td colSpan={5} className="p-6 text-center text-slate-500">No revaluation or re-entry requests raised yet.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ATTENDANCE & DEDICATED ABSENT DATES */}
      {tab === "attendance" && attendance && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="bg-white rounded-2xl p-4 border-l-4 border-navy-900">
              <div className="text-xs text-slate-500 uppercase font-semibold">Total Working Days</div>
              <div className="text-2xl font-extrabold text-navy-900 mt-1">{attendance.total_working_days}</div>
            </div>
            <div className="bg-white rounded-2xl p-4 border-l-4 border-emerald-600">
              <div className="text-xs text-slate-500 uppercase font-semibold">Present Days</div>
              <div className="text-2xl font-extrabold text-emerald-700 mt-1">{attendance.present_days}</div>
            </div>
            <div className="bg-white rounded-2xl p-4 border-l-4 border-red-600">
              <div className="text-xs text-slate-500 uppercase font-semibold">Absent Days</div>
              <div className="text-2xl font-extrabold text-red-600 mt-1">{attendance.absent_days}</div>
            </div>
            <div className="bg-white rounded-2xl p-4 border-l-4 border-royal-600">
              <div className="text-xs text-slate-500 uppercase font-semibold">Overall Attendance %</div>
              <div className="text-2xl font-extrabold text-royal-700 mt-1">{attendance.attendance_percentage}%</div>
            </div>
          </div>

          <div className="bg-white rounded-2xl p-5 shadow-sm border">
            <h3 className="font-bold text-navy-900 mb-3">Absent Details</h3>
            {attendance.absent_details.length === 0 ? (
              <p className="text-sm text-emerald-700 font-medium">100% Attendance — No absent dates recorded.</p>
            ) : (
              <table className="w-full max-w-md text-sm border">
                <thead className="bg-navy-900 text-white text-xs uppercase">
                  <tr>
                    <th className="p-2.5 text-left">Absent Date</th>
                    <th className="p-2.5 text-center">Attendance Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {attendance.absent_details.map((row, idx) => (
                    <tr key={idx}>
                      <td className="p-2.5 font-medium">{row.absent_date}</td>
                      <td className="p-2.5 text-center">
                        <span className="px-2.5 py-0.5 rounded-full bg-red-100 text-red-700 text-xs font-bold">
                          {row.attendance_status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      <MarksCardModal
        result={activeMarksCard}
        pdfUrl={activeMarksCard ? `/api/student/results/${activeMarksCard.examination_id}/marks-card-pdf` : null}
        onClose={() => setActiveMarksCard(null)}
      />
    </PortalLayout>
  );
}
