import React, { useEffect, useState } from "react";
import {
  LayoutDashboard,
  FileEdit,
  Users,
  IndianRupee,
  Download,
  Send,
  ShieldCheck,
  Clock,
  Search,
  KeyRound,
  Eye,
} from "lucide-react";
import PortalLayout from "../components/PortalLayout";
import RevaluationReviewPanel from "../components/RevaluationReviewPanel";
import QuestionPaperPreviewModal from "../components/QuestionPaperPreviewModal";
import api, { downloadAuthorizedFile, openAuthorizedPdf } from "../api/client";

export default function StaffPortal() {
  const [tab, setTab] = useState("dashboard");
  const [dash, setDash] = useState(null);
  const [classes, setClasses] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [students, setStudents] = useState([]);
  const [exams, setExams] = useState([]);
  const [papers, setPapers] = useState([]);
  const [feeData, setFeeData] = useState({ students: [], collections: [] });
  const [resultRows, setResultRows] = useState([]);
  const [revals, setRevals] = useState([]);
  const [toast, setToast] = useState({ type: "", text: "" });
  const [studentQuery, setStudentQuery] = useState("");
  const [quickStudentId, setQuickStudentId] = useState("");
  const [quickExamCfg, setQuickExamCfg] = useState({
    examination_id: "",
    exam_name: "",
    exam_type: "UNIT_TEST",
    exam_date: new Date().toISOString().slice(0, 10),
  });
  const [quickScores, setQuickScores] = useState({});
  const [quickMaxMarks, setQuickMaxMarks] = useState({});

  // Marks matrix state
  const [matrixCfg, setMatrixCfg] = useState({
    class_id: "",
    examination_id: "",
    exam_name: "",
    exam_type: "UNIT_TEST",
    exam_date: new Date().toISOString().slice(0, 10),
  });
  const [matrixSubjects, setMatrixSubjects] = useState([]);
  const [matrixRows, setMatrixRows] = useState([]);

  // Result sheet filter
  const [resFilter, setResFilter] = useState({ class_id: "", examination_id: "", include_pending: true });
  const [lastMarksDispatch, setLastMarksDispatch] = useState(null);

  // Fee collection form
  const [feeForm, setFeeForm] = useState({
    student_id: "",
    total_fees: "",
    amount: "",
    payment_mode: "CASH",
    payment_date: new Date().toISOString().slice(0, 10),
    reference_number: "",
    remarks: "",
  });
  const [lastFeeReceipt, setLastFeeReceipt] = useState(null);
  const [pinMap, setPinMap] = useState({});
  const [pinInbox, setPinInbox] = useState([]);
  const [previewQp, setPreviewQp] = useState(null);
  const [previewPin, setPreviewPin] = useState("");

  const notify = (text, type = "success") => {
    setToast({ type, text });
    setTimeout(() => setToast({ type: "", text: "" }), 5500);
  };

  const loadAll = async () => {
    try {
      const safe = (p, fallback) => p.catch((err) => {
        console.error(err);
        return { data: fallback };
      });
      const [dRes, clsRes, stRes, exRes, qpRes, pinRes, feeRes, sumRes, rvRes] = await Promise.all([
        safe(api.get("/api/staff/dashboard"), null),
        safe(api.get("/api/staff/classes"), { classes: [], subjects: [] }),
        safe(api.get("/api/staff/students"), []),
        safe(api.get("/api/staff/examinations"), []),
        safe(api.get("/api/staff/question-papers"), []),
        safe(api.get("/api/staff/question-papers/pin-inbox"), []),
        safe(api.get("/api/staff/fees/collections"), { students: [], collections: [] }),
        safe(api.get("/api/staff/results-summary?include_pending=true"), { rows: [] }),
        safe(api.get("/api/staff/revaluations"), []),
      ]);
      if (dRes.data) setDash(dRes.data);
      const clsList = clsRes.data?.classes || [];
      const subjList = clsRes.data?.subjects || [];
      setClasses(clsList);
      setSubjects(subjList);
      const stList = stRes.data || [];
      setStudents(stList);
      setExams(exRes.data || []);
      setPapers(qpRes.data || []);
      setPinInbox(pinRes.data || []);
      setFeeData(feeRes.data || { students: [], collections: [] });
      setResultRows(sumRes.data?.rows || []);
      setRevals(rvRes.data || []);
      if (clsList.length && !matrixCfg.class_id) {
        const firstPopulated = clsList.find((c) => Number(c.student_count || 0) > 0) || clsList[0];
        setMatrixCfg((prev) => ({ ...prev, class_id: String(firstPopulated.id) }));
      }
      if (subjList.length) {
        setQuickMaxMarks((prev) => {
          if (Object.keys(prev).length) return prev;
          const init = {};
          subjList.forEach((s) => { init[s.id] = 100; });
          return init;
        });
      }
    } catch (err) {
      notify(err.response?.data?.detail || "Failed to load Staff Portal data.", "error");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const loadMarksMatrix = async (classId, examId = "") => {
    if (!classId) {
      setMatrixSubjects([]);
      setMatrixRows([]);
      return;
    }
    try {
      const res = await api.get(`/api/staff/marks/matrix?class_id=${classId}${examId ? `&examination_id=${examId}` : ""}`);
      setMatrixSubjects((res.data.subjects || []).map((s) => ({ ...s, included: !s.is_published })));
      setMatrixRows((res.data.students || []).map((st) => ({ ...st, scores: { ...(st.scores || {}) } })));
    } catch (err) {
      notify(err.response?.data?.detail || "Could not load marks matrix.", "error");
    }
  };

  useEffect(() => {
    if (matrixCfg.class_id) {
      loadMarksMatrix(matrixCfg.class_id, matrixCfg.examination_id);
    }
  }, [matrixCfg.class_id, matrixCfg.examination_id]);

  const loadResultSummary = async (filters = resFilter) => {
    const qs = new URLSearchParams();
    qs.set("include_pending", String(filters.include_pending));
    if (filters.class_id) qs.set("class_id", filters.class_id);
    if (filters.examination_id) qs.set("examination_id", filters.examination_id);
    try {
      const res = await api.get(`/api/staff/results-summary?${qs.toString()}`);
      setResultRows(res.data?.rows || []);
    } catch (err) {
      notify(err.response?.data?.detail || "Could not load result sheet.", "error");
    }
  };

  const handleSaveMatrixMarks = async (submitForApproval) => {
    const activeCols = matrixSubjects.filter((s) => s.included && !s.is_published);
    if (!activeCols.length) {
      notify("Select at least one editable subject column.", "error");
      return;
    }
    const entries = matrixRows
      .map((st) => {
        const cleanScores = {};
        activeCols.forEach((col) => {
          const val = st.scores?.[col.subject_id];
          if (val !== "" && val !== undefined && val !== null) {
            cleanScores[col.subject_id] = Number(val);
          }
        });
        return Object.keys(cleanScores).length ? { student_id: st.student_id, scores: cleanScores, remarks: st.remarks || null } : null;
      })
      .filter(Boolean);

    if (!entries.length) {
      notify("Enter at least one student mark before saving.", "error");
      return;
    }

    try {
      const res = await api.post("/api/staff/marks/bulk-all-subjects", {
        examination_id: matrixCfg.examination_id ? Number(matrixCfg.examination_id) : null,
        exam_name: matrixCfg.examination_id ? null : matrixCfg.exam_name.trim(),
        exam_type: matrixCfg.exam_type,
        class_id: Number(matrixCfg.class_id),
        exam_date: matrixCfg.exam_date || null,
        submit_for_approval: submitForApproval,
        subjects: activeCols.map((c) => ({ subject_id: c.subject_id, max_marks: Number(c.max_marks) || 100 })),
        entries,
      });
      notify(res.data.message);
      await loadAll();
      await loadMarksMatrix(matrixCfg.class_id, res.data.examination_id);
    } catch (err) {
      notify(err.response?.data?.detail || "Could not save marks.", "error");
    }
  };

  const handleOpenStudentForMarks = async (stObj, examId = "") => {
    if (!stObj) return;
    setQuickStudentId(String(stObj.id));
    setTab("marks");
    try {
      const res = await api.get(`/api/staff/marks/matrix?class_id=${stObj.class_id}${examId ? `&examination_id=${examId}` : ""}`);
      const row = (res.data.students || []).find((x) => x.student_id === stObj.id);
      const nextScores = {};
      const nextMax = {};
      (res.data.subjects || []).forEach((s) => {
        nextMax[s.subject_id] = s.max_marks || 100;
        if (row?.scores?.[s.subject_id] !== undefined) {
          nextScores[s.subject_id] = row.scores[s.subject_id];
        }
      });
      setQuickMaxMarks(nextMax);
      setQuickScores(nextScores);
    } catch {
      setQuickScores({});
    }
  };

  const handleSaveQuickStudentMarks = async (submitForApproval) => {
    const stObj = students.find((s) => String(s.id) === String(quickStudentId));
    if (!stObj) {
      notify("Select or search a student by Name or Student ID first.", "error");
      return;
    }
    const cleanScores = {};
    const subjCols = [];
    subjects.forEach((s) => {
      const v = quickScores[s.id];
      if (v !== "" && v !== undefined && v !== null) {
        cleanScores[s.id] = Number(v);
        subjCols.push({ subject_id: s.id, max_marks: Number(quickMaxMarks[s.id] || 100) });
      }
    });
    if (!subjCols.length) {
      notify("Enter marks for at least one subject.", "error");
      return;
    }
    try {
      const res = await api.post("/api/staff/marks/bulk-all-subjects", {
        examination_id: quickExamCfg.examination_id ? Number(quickExamCfg.examination_id) : null,
        exam_name: quickExamCfg.examination_id ? null : quickExamCfg.exam_name.trim(),
        exam_type: quickExamCfg.exam_type,
        class_id: Number(stObj.class_id),
        exam_date: quickExamCfg.exam_date || null,
        submit_for_approval: submitForApproval,
        subjects: subjCols,
        entries: [{ student_id: stObj.id, scores: cleanScores, remarks: null }],
      });
      notify(`${res.data.message} (${stObj.student_name} - ${stObj.student_code})`);
      await loadAll();
      await loadResultSummary();
    } catch (err) {
      notify(err.response?.data?.detail || "Could not save student marks.", "error");
    }
  };

  const navItems = [
    { id: "dashboard", label: "Office Overview", icon: LayoutDashboard },
    { id: "students", label: "Students Directory", icon: Users, badge: students.length },
    { id: "marks", label: "Marks & Result Sheet", icon: FileEdit },
    { id: "revaluations", label: "Re-Entry / Revaluation", icon: Search, badge: revals.filter((r) => r.status === "PENDING").length },
    { id: "papers", label: "Confidential QP PDFs", icon: ShieldCheck, badge: papers.length },
    { id: "fees", label: "Fee Entry & Receipts", icon: IndianRupee },
  ];

  const filteredStudents = students.filter((s) => {
    const q = studentQuery.trim().toLowerCase();
    if (!q) return true;
    return (
      (s.student_name || "").toLowerCase().includes(q) ||
      (s.student_code || "").toLowerCase().includes(q) ||
      (s.class_name || "").toLowerCase().includes(q) ||
      (s.student_phone || "").toLowerCase().includes(q)
    );
  });
  const selectedQuickStudent = students.find((s) => String(s.id) === String(quickStudentId));

  const selectedFeeStudent = (feeData.students || []).find((s) => String(s.student_id) === String(feeForm.student_id));

  return (
    <PortalLayout
      title="Staff Portal"
      subtitle="AK Tuition Academic & Fee Desk"
      navItems={navItems}
      activeTab={tab}
      onSelectTab={setTab}
    >
      {toast.text && (
        <div
          className={`mb-4 p-3.5 rounded-xl border text-sm font-semibold ${
            toast.type === "error"
              ? "bg-red-50 border-red-300 text-red-800"
              : "bg-emerald-50 border-emerald-300 text-emerald-800"
          }`}
        >
          {toast.text}
        </div>
      )}

      {/* DASHBOARD */}
      {tab === "dashboard" && (
        <div className="space-y-6">
          <div className="bg-white rounded-2xl p-6 shadow-sm border border-slate-200 border-t-4 border-t-[#081B4B]">
            <h2 className="text-xl font-bold text-[#081B4B]">Welcome, {dash?.staff_name || "Office Staff"}</h2>
            <p className="text-xs sm:text-sm text-slate-600 mt-1">
              Manage all-subject marks entry, result sheet preparation, confidential watermarked question paper downloads, student fee receipts, and instant WhatsApp / SMS dispatches.
            </p>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white rounded-xl p-4 border shadow-sm">
              <div className="text-xs text-slate-500 font-semibold uppercase">Active Students</div>
              <div className="text-2xl font-extrabold text-[#081B4B] mt-1">{dash?.students_count ?? 0}</div>
            </div>
            <div className="bg-white rounded-xl p-4 border shadow-sm">
              <div className="text-xs text-slate-500 font-semibold uppercase">Examinations</div>
              <div className="text-2xl font-extrabold text-[#081B4B] mt-1">{dash?.examinations_count ?? 0}</div>
              <div className="text-[11px] text-emerald-700 mt-0.5">{dash?.published_exams_count ?? 0} Published</div>
            </div>
            <div className="bg-white rounded-xl p-4 border shadow-sm">
              <div className="text-xs text-slate-500 font-semibold uppercase">Question Papers</div>
              <div className="text-2xl font-extrabold text-[#081B4B] mt-1">{dash?.question_papers_count ?? 0}</div>
              <div className="text-[11px] text-slate-500 mt-0.5">Confidential QR PDFs ready</div>
            </div>
            <div className="bg-white rounded-xl p-4 border shadow-sm">
              <div className="text-xs text-slate-500 font-semibold uppercase">Verified Receipts</div>
              <div className="text-2xl font-extrabold text-emerald-700 mt-1">{dash?.verified_receipts_count ?? 0}</div>
            </div>
          </div>

          <div className="grid sm:grid-cols-3 gap-4">
            <button onClick={() => setTab("marks")} className="p-4 rounded-xl bg-white border hover:border-[#081B4B] text-left shadow-sm">
              <div className="font-bold text-sm text-[#081B4B]">1. Marks Entry & Result Sheet</div>
              <div className="text-xs text-slate-500 mt-1">Enter marks, download Staff Result Sheet PDF, and SMS/WhatsApp marks links.</div>
            </button>
            <button onClick={() => setTab("papers")} className="p-4 rounded-xl bg-white border hover:border-[#081B4B] text-left shadow-sm">
              <div className="font-bold text-sm text-[#081B4B]">2. Confidential Question Papers</div>
              <div className="text-xs text-slate-500 mt-1">Check teacher submission times and download watermarked exam papers.</div>
            </button>
            <button onClick={() => setTab("fees")} className="p-4 rounded-xl bg-white border hover:border-[#081B4B] text-left shadow-sm">
              <div className="font-bold text-sm text-[#081B4B]">3. Fee Entry & Receipt SMS</div>
              <div className="text-xs text-slate-500 mt-1">Record student fees and send verified PDF receipt links directly to student phones.</div>
            </button>
          </div>
        </div>
      )}

      {/* STUDENTS DIRECTORY */}
      {tab === "students" && (
        <div className="space-y-4">
          <div className="bg-white rounded-2xl p-5 shadow-sm border space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-bold text-[#081B4B] text-lg">All Students Directory (Quick Marks &amp; Fee Access)</h3>
                <p className="text-xs text-slate-500">Search any student by Name or ID (e.g. AK001) and click Enter Marks or Collect Fee.</p>
              </div>
              <div className="relative w-full sm:w-72">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  placeholder="Search Student Name, ID, Phone..."
                  value={studentQuery}
                  onChange={(e) => setStudentQuery(e.target.value)}
                  className="w-full rounded-lg border pl-9 pr-3 py-2 text-xs outline-none focus:border-[#081B4B]"
                />
              </div>
            </div>
            <div className="overflow-x-auto border rounded-xl">
              <table className="w-full text-xs">
                <thead className="bg-[#081B4B] text-white">
                  <tr>
                    <th className="p-2.5 text-left">Student ID</th>
                    <th className="p-2.5 text-left">Student Name</th>
                    <th className="p-2.5 text-left">Class</th>
                    <th className="p-2.5 text-left">Mobile</th>
                    <th className="p-2.5 text-right">Quick Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredStudents.map((s) => (
                    <tr key={s.id} className="border-t hover:bg-blue-50/40">
                      <td className="p-2.5 font-mono font-bold text-[#081B4B]">{s.student_code}</td>
                      <td className="p-2.5 font-semibold">{s.student_name}</td>
                      <td className="p-2.5">{s.class_name}</td>
                      <td className="p-2.5">{s.student_phone || s.parent_phone || "-"}</td>
                      <td className="p-2.5 text-right space-x-1.5 whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => handleOpenStudentForMarks(s)}
                          className="px-3 py-1 rounded-lg bg-[#081B4B] text-white font-semibold"
                        >
                          Enter Marks
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            const fSt = (feeData.students || []).find((x) => x.student_id === s.id);
                            setFeeForm((prev) => ({
                              ...prev,
                              student_id: String(s.id),
                              total_fees: fSt ? String(fSt.total_fees) : "",
                            }));
                            setTab("fees");
                          }}
                          className="px-3 py-1 rounded-lg border border-[#081B4B] text-[#081B4B] font-semibold"
                        >
                          Fee Entry
                        </button>
                      </td>
                    </tr>
                  ))}
                  {filteredStudents.length === 0 && (
                    <tr><td colSpan={5} className="p-6 text-center text-slate-500">No students match &quot;{studentQuery}&quot;.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* MARKS ENTRY & RESULT SHEET PREPARATION */}
      {tab === "marks" && (
        <div className="space-y-6">
          {/* DIRECT STUDENT LOOKUP & INDIVIDUAL MARKS CARD ENTRY */}
          <div className="bg-white rounded-2xl p-5 shadow-sm border space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-bold text-[#081B4B] text-lg">Quick Marks Entry by Student Name / Student ID</h3>
                <p className="text-xs text-slate-500">Search or select any student across all classes, choose/enter an Examination, type subject marks, and save immediately.</p>
              </div>
            </div>

            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-sm">
              <div className="relative">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  placeholder="Filter by Name or ID (e.g. AK001)..."
                  value={studentQuery}
                  onChange={(e) => setStudentQuery(e.target.value)}
                  className="w-full rounded-lg border pl-9 pr-3 py-2"
                />
              </div>

              <select
                value={quickStudentId}
                onChange={(e) => {
                  const st = students.find((x) => String(x.id) === String(e.target.value));
                  handleOpenStudentForMarks(st, quickExamCfg.examination_id);
                }}
                className="rounded-lg border px-3 py-2 lg:col-span-2"
              >
                <option value="">-- Select Student ({filteredStudents.length} available) --</option>
                {filteredStudents.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.student_code} — {s.student_name} ({s.class_name})
                  </option>
                ))}
              </select>

              <select
                value={quickExamCfg.examination_id}
                onChange={(e) => {
                  const eid = e.target.value;
                  setQuickExamCfg({ ...quickExamCfg, examination_id: eid });
                  if (selectedQuickStudent) handleOpenStudentForMarks(selectedQuickStudent, eid);
                }}
                className="rounded-lg border px-3 py-2"
              >
                <option value="">+ New Exam / Re-Exam</option>
                {exams
                  .filter((ex) => !selectedQuickStudent || String(ex.class_id) === String(selectedQuickStudent.class_id))
                  .map((ex) => <option key={ex.id} value={ex.id}>{ex.name} ({ex.status})</option>)}
              </select>

              {!quickExamCfg.examination_id && (
                <>
                  <input
                    placeholder="New Exam Name (e.g. Unit Test 2)"
                    value={quickExamCfg.exam_name}
                    onChange={(e) => setQuickExamCfg({ ...quickExamCfg, exam_name: e.target.value })}
                    className="rounded-lg border px-3 py-2"
                  />
                  <select
                    value={quickExamCfg.exam_type}
                    onChange={(e) => setQuickExamCfg({ ...quickExamCfg, exam_type: e.target.value })}
                    className="rounded-lg border px-3 py-2"
                  >
                    <option value="UNIT_TEST">Unit Test</option>
                    <option value="MID_TERM">Mid Term</option>
                    <option value="FINAL">Final Examination</option>
                    <option value="RE_EXAMINATION">Re-Examination</option>
                  </select>
                  <input
                    type="date"
                    value={quickExamCfg.exam_date}
                    onChange={(e) => setQuickExamCfg({ ...quickExamCfg, exam_date: e.target.value })}
                    className="rounded-lg border px-3 py-2"
                  />
                </>
              )}
            </div>

            {selectedQuickStudent ? (
              <div className="space-y-3 pt-2 border-t">
                <div className="text-xs font-bold text-[#081B4B]">
                  Entering Marks for: {selectedQuickStudent.student_name} ({selectedQuickStudent.student_code}) • {selectedQuickStudent.class_name}
                </div>
                <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
                  {subjects.map((sub) => (
                    <div key={sub.id} className="p-2.5 rounded-xl bg-slate-50 border flex items-center justify-between gap-2">
                      <span className="font-bold text-slate-800">{sub.name} ({sub.code})</span>
                      <div className="flex items-center gap-1.5">
                        <input
                          type="number"
                          min="0"
                          max={quickMaxMarks[sub.id] || 100}
                          step="0.5"
                          placeholder="Marks"
                          value={quickScores[sub.id] ?? ""}
                          onChange={(e) => setQuickScores({ ...quickScores, [sub.id]: e.target.value })}
                          className="w-16 rounded border px-2 py-1 text-center font-bold bg-white"
                        />
                        <span className="text-slate-400">/</span>
                        <input
                          type="number"
                          min="1"
                          value={quickMaxMarks[sub.id] ?? 100}
                          onChange={(e) => setQuickMaxMarks({ ...quickMaxMarks, [sub.id]: e.target.value })}
                          className="w-14 rounded border px-1.5 py-1 text-center bg-white"
                        />
                      </div>
                    </div>
                  ))}
                </div>
                <div className="flex flex-wrap gap-3">
                  <button
                    type="button"
                    onClick={() => handleSaveQuickStudentMarks(false)}
                    className="px-4 py-2 rounded-xl border border-[#081B4B] text-[#081B4B] text-xs font-bold"
                  >
                    Save Student Draft Marks
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSaveQuickStudentMarks(true)}
                    className="px-5 py-2 rounded-xl bg-[#081B4B] hover:bg-blue-800 text-white text-xs font-bold"
                  >
                    Save &amp; Submit Student Marks for Admin Approval
                  </button>
                </div>
              </div>
            ) : (
              <div className="p-3 rounded-xl bg-blue-50/70 border border-blue-200 text-xs text-[#081B4B]">
                Select any student from the dropdown above (or use the Class All-Subjects Matrix below) to enter marks.
              </div>
            )}
          </div>

          <div className="bg-white rounded-2xl p-5 shadow-sm border space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-bold text-[#081B4B] text-lg">Class All-Subjects Marks Entry (Bulk Matrix)</h3>
                <p className="text-xs text-slate-500">Select Class and existing Examination (or create a new Exam/Re-Exam), enter subject scores, and save.</p>
              </div>
            </div>

            <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3 text-sm">
              <select
                value={matrixCfg.class_id}
                onChange={(e) => setMatrixCfg({ ...matrixCfg, class_id: e.target.value, examination_id: "" })}
                className="rounded-lg border px-3 py-2"
              >
                <option value="">Select Class</option>
                {classes.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.section}) — {c.student_count ?? 0} students</option>)}
              </select>

              <select
                value={matrixCfg.examination_id}
                onChange={(e) => setMatrixCfg({ ...matrixCfg, examination_id: e.target.value })}
                className="rounded-lg border px-3 py-2"
              >
                <option value="">+ New Examination / Re-Exam</option>
                {exams
                  .filter((ex) => !matrixCfg.class_id || String(ex.class_id) === String(matrixCfg.class_id))
                  .map((ex) => <option key={ex.id} value={ex.id}>{ex.name} ({ex.status})</option>)}
              </select>

              {!matrixCfg.examination_id && (
                <>
                  <input
                    placeholder="New Exam Name"
                    value={matrixCfg.exam_name}
                    onChange={(e) => setMatrixCfg({ ...matrixCfg, exam_name: e.target.value })}
                    className="rounded-lg border px-3 py-2"
                  />
                  <select
                    value={matrixCfg.exam_type}
                    onChange={(e) => setMatrixCfg({ ...matrixCfg, exam_type: e.target.value })}
                    className="rounded-lg border px-3 py-2"
                  >
                    <option value="UNIT_TEST">Unit Test</option>
                    <option value="MID_TERM">Mid Term</option>
                    <option value="FINAL">Final Examination</option>
                    <option value="RE_EXAMINATION">Re-Examination</option>
                  </select>
                </>
              )}
              <input
                type="date"
                value={matrixCfg.exam_date}
                onChange={(e) => setMatrixCfg({ ...matrixCfg, exam_date: e.target.value })}
                className="rounded-lg border px-3 py-2"
              />
            </div>

            {matrixSubjects.length > 0 && (
              <div className="flex flex-wrap gap-2 text-xs">
                {matrixSubjects.map((sub, idx) => (
                  <label key={sub.subject_id} className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border bg-slate-50">
                    <input
                      type="checkbox"
                      disabled={sub.is_published}
                      checked={sub.included}
                      onChange={(e) => {
                        const copy = [...matrixSubjects];
                        copy[idx].included = e.target.checked;
                        setMatrixSubjects(copy);
                      }}
                    />
                    <span className="font-semibold text-slate-800">{sub.code || sub.name}</span>
                    <input
                      type="number"
                      min="1"
                      className="w-12 rounded border px-1 py-0.5 text-[11px] bg-white"
                      value={sub.max_marks}
                      onChange={(e) => {
                        const copy = [...matrixSubjects];
                        copy[idx].max_marks = e.target.value;
                        setMatrixSubjects(copy);
                      }}
                    />
                  </label>
                ))}
              </div>
            )}

            {matrixRows.length > 0 ? (
              <div className="overflow-x-auto border rounded-xl">
                <table className="w-full text-xs">
                  <thead className="bg-[#081B4B] text-white">
                    <tr>
                      <th className="p-2.5 text-left">Code</th>
                      <th className="p-2.5 text-left">Student Name</th>
                      {matrixSubjects.filter((s) => s.included).map((s) => (
                        <th key={s.subject_id} className="p-2.5 text-center">{s.code || s.name} (/{s.max_marks})</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {matrixRows.map((st, rIdx) => (
                      <tr key={st.student_id} className="border-t">
                        <td className="p-2 font-mono font-bold text-[#081B4B]">{st.student_code}</td>
                        <td className="p-2 font-semibold">{st.student_name}</td>
                        {matrixSubjects.filter((s) => s.included).map((col) => (
                          <td key={col.subject_id} className="p-1.5 text-center">
                            <input
                              type="number"
                              min="0"
                              max={col.max_marks}
                              step="0.5"
                              disabled={col.is_published}
                              value={st.scores?.[col.subject_id] ?? ""}
                              onChange={(e) => {
                                const copy = [...matrixRows];
                                copy[rIdx].scores = { ...copy[rIdx].scores, [col.subject_id]: e.target.value };
                                setMatrixRows(copy);
                              }}
                              className="w-16 rounded border px-2 py-1 text-center"
                            />
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
                No active students found in this class. Select another class with enrolled students (student counts shown in the dropdown), or use the <strong>Quick Marks Entry by Student Name / Student ID</strong> card right above.
              </div>
            )}

            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => handleSaveMatrixMarks(false)}
                className="px-4 py-2 rounded-xl border border-[#081B4B] text-[#081B4B] text-xs font-bold"
              >
                Save Draft Marks
              </button>
              <button
                type="button"
                onClick={() => handleSaveMatrixMarks(true)}
                className="px-5 py-2 rounded-xl bg-[#081B4B] hover:bg-blue-800 text-white text-xs font-bold"
              >
                Submit Marks for Admin Approval (PENDING)
              </button>
            </div>
          </div>

          {/* PREPARED RESULT SHEET & SMS DISPATCH */}
          <div className="bg-white rounded-2xl p-5 shadow-sm border space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-bold text-[#081B4B] text-lg">Prepared Result Sheets & Student Marks Dispatch</h3>
                <p className="text-xs text-slate-500">Download full Result Sheet PDF or send individual Marks Card PDF links via WhatsApp &amp; SMS.</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => {
                    const qs = new URLSearchParams({ include_pending: String(resFilter.include_pending) });
                    if (resFilter.class_id) qs.set("class_id", resFilter.class_id);
                    if (resFilter.examination_id) qs.set("examination_id", resFilter.examination_id);
                    downloadAuthorizedFile(`/api/staff/results-pdf?${qs.toString()}`, "AK_Staff_Result_Sheet.pdf");
                  }}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#081B4B] text-white text-xs font-bold"
                >
                  <Download className="w-4 h-4" /> Download Banner / Poster PDF
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const qs = new URLSearchParams({ include_pending: String(resFilter.include_pending) });
                    if (resFilter.class_id) qs.set("class_id", resFilter.class_id);
                    if (resFilter.examination_id) qs.set("examination_id", resFilter.examination_id);
                    const url = `${window.location.origin}/api/public/overall-marksheet/pdf?${qs.toString()}`;
                    navigator.clipboard?.writeText(url);
                    notify(`One-Click Overall Mark Sheet PDF link copied: ${url}`);
                  }}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-bold"
                >
                  Copy One-Click PDF Link
                </button>
                <a
                  href={`/overall-marksheet?${new URLSearchParams({
                    ...(resFilter.class_id ? { class_id: resFilter.class_id } : {}),
                    ...(resFilter.examination_id ? { examination_id: resFilter.examination_id } : {}),
                    include_pending: String(resFilter.include_pending),
                  }).toString()}`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#C9A227] text-[#081B4B] text-xs font-bold"
                >
                  Open Poster Link ↗
                </a>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3 text-xs">
              <select
                value={resFilter.class_id}
                onChange={(e) => {
                  const next = { ...resFilter, class_id: e.target.value };
                  setResFilter(next);
                  loadResultSummary(next);
                }}
                className="rounded-lg border px-3 py-1.5"
              >
                <option value="">All Classes</option>
                {classes.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.section})</option>)}
              </select>
              <select
                value={resFilter.examination_id}
                onChange={(e) => {
                  const next = { ...resFilter, examination_id: e.target.value };
                  setResFilter(next);
                  loadResultSummary(next);
                }}
                className="rounded-lg border px-3 py-1.5"
              >
                <option value="">All Examinations</option>
                {exams.map((ex) => <option key={ex.id} value={ex.id}>{ex.name}</option>)}
              </select>
              <label className="inline-flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={resFilter.include_pending}
                  onChange={(e) => {
                    const next = { ...resFilter, include_pending: e.target.checked };
                    setResFilter(next);
                    loadResultSummary(next);
                  }}
                />
                <span>Include Draft/Pending Results</span>
              </label>
            </div>

            {lastMarksDispatch && (
              <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-emerald-900">{lastMarksDispatch.message}</span>
                <div className="flex flex-wrap gap-2">
                  {(lastMarksDispatch.dispatches || []).map((d, idx) => (
                    <React.Fragment key={idx}>
                      {d.whatsapp_url && (
                        <a href={d.whatsapp_url} target="_blank" rel="noreferrer" className="px-2.5 py-1 rounded bg-emerald-700 text-white font-bold">
                          WhatsApp ({d.target})
                        </a>
                      )}
                      {d.sms_url && (
                        <a href={d.sms_url} className="px-2.5 py-1 rounded bg-blue-700 text-white font-bold">
                          SMS ({d.target})
                        </a>
                      )}
                    </React.Fragment>
                  ))}
                </div>
              </div>
            )}

            <div className="overflow-x-auto border rounded-xl">
              <table className="w-full text-xs">
                <thead className="bg-slate-100 text-slate-700">
                  <tr>
                    <th className="p-2.5 text-left">Student</th>
                    <th className="p-2.5 text-left">Exam</th>
                    <th className="p-2.5 text-left">Subjects</th>
                    <th className="p-2.5 text-center">Total / %</th>
                    <th className="p-2.5 text-center">Status</th>
                    <th className="p-2.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {resultRows.map((r) => (
                    <tr key={`${r.examination_id}-${r.student_id}`} className="border-t">
                      <td className="p-2.5">
                        <div className="font-bold text-[#081B4B]">{r.student_name} ({r.student_code})</div>
                        <div className="text-[11px] text-slate-500">{r.class_name}</div>
                      </td>
                      <td className="p-2.5 font-semibold">{r.exam_name}</td>
                      <td className="p-2.5 text-slate-600">{r.subjects_summary}</td>
                      <td className="p-2.5 text-center font-bold">{r.total_obtained}/{r.total_max} ({r.percentage}% {r.grade})</td>
                      <td className="p-2.5 text-center">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${r.is_published ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
                          {r.is_published ? "PUBLISHED" : (r.mark_statuses || []).join("/")}
                        </span>
                      </td>
                      <td className="p-2.5 text-right space-x-1.5 whitespace-nowrap">
                        <a
                          href={r.marksheet_pdf_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-100 hover:bg-slate-200 text-slate-800 font-semibold"
                        >
                          <Download className="w-3 h-3" /> Card PDF
                        </a>
                        <button
                          type="button"
                          onClick={async () => {
                            try {
                              const res = await api.post("/api/staff/notifications/send-marks", {
                                student_id: r.student_id,
                                examination_id: r.examination_id,
                                send_sms_gateway: true,
                              });
                              setLastMarksDispatch(res.data);
                              notify(res.data.message);
                            } catch (err) {
                              notify(err.response?.data?.detail || "Failed to send marks notification.", "error");
                            }
                          }}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#081B4B] text-white font-semibold"
                        >
                          <Send className="w-3 h-3" /> Send Marks SMS/WA
                        </button>
                      </td>
                    </tr>
                  ))}
                  {resultRows.length === 0 && (
                    <tr><td colSpan={6} className="p-6 text-center text-slate-500">No marks records found for the selected filter.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* RE-ENTRY & REVALUATION REQUESTS */}
      {tab === "revaluations" && (
        <RevaluationReviewPanel revals={revals} apiPrefix="/api/staff" onReviewed={loadAll} notify={notify} />
      )}

      {/* CONFIDENTIAL QUESTION PAPERS */}
      {tab === "papers" && (
        <div className="space-y-4">
          <div className="bg-amber-50 border border-amber-300 rounded-2xl p-4 text-xs text-amber-950 flex items-start gap-3">
            <ShieldCheck className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
            <div>
              <div className="font-bold text-sm">Authorized Staff Confidential Question Paper Vault (PIN Protected)</div>
              <p className="mt-0.5">
                Only Administrator-approved papers appear here. Enter the <strong>6-digit Secure PIN</strong> issued by Admin (or click <strong>Use Dispatched PIN</strong> below) to unlock Standard Selectable Preview or open the PDF (stamping light transparent Subject/AK watermarks, download timestamp, and page QR verification).
              </p>
            </div>
          </div>

          {pinInbox.length > 0 && (
            <div className="bg-indigo-50 border border-indigo-200 rounded-2xl p-4 space-y-2 text-xs">
              <div className="font-bold text-indigo-950 flex items-center gap-1.5">
                <KeyRound className="w-4 h-4 text-indigo-700" /> Secure Staff PINs Dispatched by Administrator ({pinInbox.length})
              </div>
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2">
                {pinInbox.map((item) => (
                  <div key={item.paper_id} className="bg-white rounded-xl p-2.5 border border-indigo-200 flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-bold text-[#081B4B] truncate">{item.paper_code} • {item.title}</div>
                      <div className="text-[11px] text-slate-600">{item.class_name} • {item.subject_name}</div>
                      <div className="font-mono font-extrabold text-indigo-800 mt-0.5">PIN: {item.staff_download_pin}</div>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setPinMap((prev) => ({ ...prev, [item.paper_id]: item.staff_download_pin }));
                        notify(`PIN ${item.staff_download_pin} filled for ${item.paper_code}. Click Unlock Selectable Text or Open PDF!`);
                      }}
                      className="px-2.5 py-1.5 rounded-lg bg-indigo-700 hover:bg-indigo-800 text-white font-bold shrink-0 text-[11px]"
                    >
                      Use PIN
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="grid sm:grid-cols-2 gap-4">
            {papers.map((p) => {
              const enteredPin = pinMap[p.id] || "";
              return (
                <div key={p.id} className="bg-white rounded-2xl p-5 shadow-sm border flex flex-col justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[11px] font-mono font-bold px-2 py-0.5 rounded bg-blue-50 text-[#081B4B]">AKQP-{p.id}</span>
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 uppercase">Admin Approved</span>
                        {p.qpds_unlock_at_label && (
                          <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase ${p.qpds_is_sealed ? "bg-red-100 text-red-800" : "bg-indigo-100 text-indigo-800"}`}>
                            {p.qpds_is_sealed ? `QPDS SEALED UNTIL ${p.qpds_unlock_at_label}` : `QPDS UNLOCKED`}
                          </span>
                        )}
                        {p.qpds_expires_at_label && (
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-100 text-amber-900 uppercase">
                            2-Hr Window: Auto-Disappears {p.qpds_expires_at_label}
                          </span>
                        )}
                      </div>
                      <span className="inline-flex items-center gap-1 text-[11px] text-emerald-700 font-semibold">
                        <Clock className="w-3.5 h-3.5" /> Approved: {p.approved_at_label || p.submitted_at_label}
                      </span>
                    </div>
                    <h4 className="font-bold text-[#081B4B] text-base mt-2">{p.title}</h4>
                    <div className="text-xs text-slate-600 mt-1 space-y-0.5">
                      <div>Exam: <strong>{p.exam_name}</strong></div>
                      <div>{p.class_name} • {p.subject_name} ({p.subject_code}) • {p.question_count} Questions • {p.total_marks} Marks ({p.duration_minutes} mins)</div>
                      <div>Prepared by: <strong>{p.teacher_name}</strong> • Teacher Sent: {p.submitted_at_label}</div>
                      {p.staff_downloaded_at_label && (
                        <div className="text-[11px] font-semibold text-royal-700">
                          Last Downloaded: {p.staff_downloaded_at_label} by {p.staff_downloaded_by} ({p.staff_download_count}x)
                        </div>
                      )}
                    </div>
                  </div>
                  <div className="space-y-2 pt-2 border-t">
                    <div className="flex items-center gap-2">
                      <KeyRound className="w-4 h-4 text-slate-500 shrink-0" />
                      <input
                        placeholder="Enter 6-digit Admin Secure PIN"
                        value={enteredPin}
                        onChange={(e) => setPinMap({ ...pinMap, [p.id]: e.target.value })}
                        className="w-full rounded-lg border px-3 py-1.5 text-xs font-mono tracking-wider"
                      />
                    </div>
                    <div className="grid sm:grid-cols-2 gap-2">
                      <button
                        type="button"
                        onClick={async () => {
                          if (!enteredPin.trim()) {
                            notify("Enter the 6-digit Secure PIN issued by Administrator first.", "error");
                            return;
                          }
                          try {
                            const res = await api.post(`/api/staff/question-papers/${p.id}/preview`, { pin: enteredPin.trim() });
                            setPreviewQp(res.data);
                            setPreviewPin(enteredPin.trim());
                          } catch (err) {
                            notify(err.response?.data?.detail || "Invalid PIN.", "error");
                          }
                        }}
                        className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-[#081B4B] hover:bg-royal-700 text-white text-xs font-bold"
                      >
                        <Eye className="w-4 h-4" /> Unlock Selectable Text
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          if (!enteredPin.trim()) {
                            notify("Enter the 6-digit Secure PIN issued by Administrator first.", "error");
                            return;
                          }
                          try {
                            await openAuthorizedPdf(
                              `/api/staff/question-papers/${p.id}/pdf?pin=${encodeURIComponent(enteredPin.trim())}`,
                              `AK_CONFIDENTIAL_QP_${p.id}.pdf`
                            );
                            notify(`Question paper AKQP-${p.id} opened cleanly!`);
                            loadAll();
                          } catch (err) {
                            notify(err.parsedMessage || err.response?.data?.detail || "Invalid Secure PIN or expired.", "error");
                            loadAll();
                          }
                        }}
                        className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-red-800 hover:bg-red-900 text-white text-xs font-bold"
                      >
                        <Download className="w-4 h-4" /> Open Confidential QP PDF
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          if (!enteredPin.trim()) {
                            notify("Enter the 6-digit Secure PIN issued by Administrator first.", "error");
                            return;
                          }
                          try {
                            await openAuthorizedPdf(
                              `/api/staff/question-papers/${p.id}/scheme-pdf?pin=${encodeURIComponent(enteredPin.trim())}`,
                              `AK_CONFIDENTIAL_SCHEME_${p.id}.pdf`
                            );
                            notify(`Answer Sheet / Scheme AKQP-${p.id} opened cleanly!`);
                          } catch (err) {
                            notify(err.parsedMessage || err.response?.data?.detail || "Invalid Secure PIN or expired.", "error");
                            loadAll();
                          }
                        }}
                        className="sm:col-span-2 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-bold"
                      >
                        <Download className="w-4 h-4" /> Open Answer Sheet / Scheme PDF
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
            {papers.length === 0 && (
              <div className="sm:col-span-2 bg-white rounded-2xl p-8 text-center text-slate-500 border">
                No Admin-approved question papers dispatched yet. Once Admin approves a paper and issues a Secure PIN, it appears here.
              </div>
            )}
          </div>

          <QuestionPaperPreviewModal
            paper={previewQp}
            onClose={() => setPreviewQp(null)}
            onCopied={(msg) => notify(msg)}
            onDownloadPdf={async () => {
              try {
                await openAuthorizedPdf(
                  `/api/staff/question-papers/${previewQp.id}/pdf?pin=${encodeURIComponent(previewPin)}`,
                  `AK_CONFIDENTIAL_QP_${previewQp.id}.pdf`
                );
                loadAll();
              } catch (err) {
                notify(err.parsedMessage || err.response?.data?.detail || "Download failed.", "error");
              }
            }}
          />
        </div>
      )}

      {/* FEES ENTRY & RECEIPT SMS/WA */}
      {tab === "fees" && (
        <div className="space-y-6">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                const res = await api.post("/api/staff/fees/collect", {
                  student_id: Number(feeForm.student_id),
                  total_fees: feeForm.total_fees !== "" ? Number(feeForm.total_fees) : null,
                  amount: Number(feeForm.amount),
                  payment_mode: feeForm.payment_mode,
                  payment_date: feeForm.payment_date || null,
                  reference_number: feeForm.reference_number || null,
                  remarks: feeForm.remarks || null,
                });
                setLastFeeReceipt(res.data);
                notify(res.data.message);
                setFeeForm({
                  student_id: "",
                  total_fees: "",
                  amount: "",
                  payment_mode: "CASH",
                  payment_date: new Date().toISOString().slice(0, 10),
                  reference_number: "",
                  remarks: "",
                });
                loadAll();
              } catch (err) {
                notify(err.response?.data?.detail || "Fee entry failed.", "error");
              }
            }}
            className="bg-white rounded-2xl p-5 shadow-sm border space-y-4"
          >
            <h3 className="font-bold text-[#081B4B] text-lg">Student Fee Entry &amp; Official Receipt Dispatch</h3>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 text-sm">
              <select
                required
                value={feeForm.student_id}
                onChange={(e) => {
                  const sid = e.target.value;
                  const stObj = (feeData.students || []).find((x) => String(x.student_id) === String(sid));
                  setFeeForm({ ...feeForm, student_id: sid, total_fees: stObj ? String(stObj.total_fees) : "" });
                }}
                className="rounded-lg border px-3 py-2 lg:col-span-2"
              >
                <option value="">Select Student</option>
                {(feeData.students || []).map((s) => (
                  <option key={s.student_id} value={s.student_id}>
                    {s.student_code} — {s.student_name} ({s.class_name}) | Paid: Rs.{s.paid_amount}
                  </option>
                ))}
              </select>
              <input
                type="number"
                min="0"
                step="1"
                placeholder="Total Fees Assigned (Rs.)"
                value={feeForm.total_fees}
                onChange={(e) => setFeeForm({ ...feeForm, total_fees: e.target.value })}
                className="rounded-lg border px-3 py-2"
              />
              <input
                type="number"
                required
                min="1"
                step="1"
                placeholder="Paid Amount Now (Rs.)"
                value={feeForm.amount}
                onChange={(e) => setFeeForm({ ...feeForm, amount: e.target.value })}
                className="rounded-lg border px-3 py-2"
              />
              <select
                value={feeForm.payment_mode}
                onChange={(e) => setFeeForm({ ...feeForm, payment_mode: e.target.value })}
                className="rounded-lg border px-3 py-2"
              >
                <option value="CASH">CASH</option>
                <option value="UPI">UPI</option>
                <option value="BANK_TRANSFER">BANK_TRANSFER</option>
                <option value="OTHER">OTHER</option>
              </select>
              <input
                type="date"
                value={feeForm.payment_date}
                onChange={(e) => setFeeForm({ ...feeForm, payment_date: e.target.value })}
                className="rounded-lg border px-3 py-2"
              />
              <input
                placeholder="UPI / Bank Reference No. (optional)"
                value={feeForm.reference_number}
                onChange={(e) => setFeeForm({ ...feeForm, reference_number: e.target.value })}
                className="rounded-lg border px-3 py-2"
              />
              <input
                placeholder="Remarks (e.g. Term Fee Installment)"
                value={feeForm.remarks}
                onChange={(e) => setFeeForm({ ...feeForm, remarks: e.target.value })}
                className="rounded-lg border px-3 py-2 lg:col-span-2"
              />
            </div>

            {selectedFeeStudent && (
              <div className="p-3 rounded-xl bg-slate-50 border text-xs flex flex-wrap gap-4">
                <span>Student Phone: <strong>{selectedFeeStudent.student_phone || "Not set"}</strong></span>
                <span>Parent Phone: <strong>{selectedFeeStudent.parent_phone || "Not set"}</strong></span>
                <span>Current Balance: <strong>Rs. {selectedFeeStudent.pending_amount}</strong></span>
              </div>
            )}

            <button type="submit" className="px-6 py-2.5 rounded-xl bg-[#081B4B] hover:bg-blue-800 text-white text-sm font-bold">
              Issue Verified Receipt &amp; Send SMS/WhatsApp
            </button>
          </form>

          {lastFeeReceipt && (
            <div className="bg-emerald-50 border border-emerald-300 rounded-2xl p-4 text-xs flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="font-bold text-emerald-900">Receipt {lastFeeReceipt.receipt_number} Issued</div>
                <div className="text-emerald-800 mt-0.5">{lastFeeReceipt.message}</div>
              </div>
              <div className="flex flex-wrap gap-2">
                {lastFeeReceipt.receipt_pdf_url && (
                  <a href={lastFeeReceipt.receipt_pdf_url} target="_blank" rel="noreferrer" className="px-3 py-1.5 rounded-lg bg-[#081B4B] text-white font-bold">
                    Open Receipt PDF
                  </a>
                )}
                {(lastFeeReceipt.dispatches || []).map((d, idx) => (
                  <React.Fragment key={idx}>
                    {d.whatsapp_url && (
                      <a href={d.whatsapp_url} target="_blank" rel="noreferrer" className="px-3 py-1.5 rounded-lg bg-emerald-700 text-white font-bold">
                        WhatsApp ({d.target})
                      </a>
                    )}
                    {d.sms_url && (
                      <a href={d.sms_url} className="px-3 py-1.5 rounded-lg bg-blue-700 text-white font-bold">
                        SMS ({d.target})
                      </a>
                    )}
                  </React.Fragment>
                ))}
              </div>
            </div>
          )}

          <div className="bg-white rounded-2xl p-5 shadow-sm border overflow-x-auto">
            <h3 className="font-bold text-[#081B4B] text-base mb-3">Recent Fee Collections &amp; Official Receipts</h3>
            <table className="w-full text-xs">
              <thead className="bg-slate-100 text-slate-700">
                <tr>
                  <th className="p-2.5 text-left">Receipt</th>
                  <th className="p-2.5 text-left">Student</th>
                  <th className="p-2.5 text-center">Amount</th>
                  <th className="p-2.5 text-center">Mode / Date</th>
                  <th className="p-2.5 text-center">Status</th>
                  <th className="p-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {(feeData.collections || []).map((c) => (
                  <tr key={c.id} className="border-t">
                    <td className="p-2.5 font-mono font-bold text-[#081B4B]">{c.receipt_number || `PAY-${c.id}`}</td>
                    <td className="p-2.5">
                      <div className="font-semibold">{c.student_name} ({c.student_code})</div>
                      <div className="text-[11px] text-slate-500">{c.class_name}</div>
                    </td>
                    <td className="p-2.5 text-center font-bold">Rs. {c.amount}</td>
                    <td className="p-2.5 text-center">{c.payment_mode} • {c.payment_date}</td>
                    <td className="p-2.5 text-center">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${c.status === "VERIFIED" ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
                        {c.status}
                      </span>
                    </td>
                    <td className="p-2.5 text-right space-x-1.5 whitespace-nowrap">
                      {c.status === "VERIFIED" && (
                        <>
                          <button
                            type="button"
                            onClick={() => downloadAuthorizedFile(`/api/staff/fees/${c.id}/receipt-pdf`, `AK_FeeReceipt_${c.student_code}_${c.id}.pdf`)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-100 hover:bg-slate-200 font-semibold"
                          >
                            <Download className="w-3 h-3" /> PDF
                          </button>
                          <button
                            type="button"
                            onClick={async () => {
                              try {
                                const res = await api.post(`/api/staff/fees/${c.id}/send-receipt`);
                                setLastFeeReceipt(res.data);
                                notify(res.data.message);
                              } catch (err) {
                                notify(err.response?.data?.detail || "Could not send receipt.", "error");
                              }
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#081B4B] text-white font-semibold"
                          >
                            <Send className="w-3 h-3" /> Send Receipt SMS/WA
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </PortalLayout>
  );
}
