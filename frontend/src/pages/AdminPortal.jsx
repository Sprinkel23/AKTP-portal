import React, { useEffect, useState } from "react";
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import {
  LayoutDashboard,
  Users,
  UserCheck,
  BookOpen,
  IndianRupee,
  Calendar,
  CheckSquare,
  Bell,
  Megaphone,
  FileSpreadsheet,
  Settings,
  Plus,
  Download,
  Trash2,
  Edit3,
  Upload,
  Check,
  X,
  Eye,
  KeyRound,
  Copy,
  HelpCircle,
  Landmark,
  ShieldCheck,
  Clock,
  Award,
  Send,
  ExternalLink,
  RefreshCw,
  MessageSquare,
} from "lucide-react";
import PortalLayout from "../components/PortalLayout";
import RevaluationReviewPanel from "../components/RevaluationReviewPanel";
import QuestionPaperPreviewModal from "../components/QuestionPaperPreviewModal";
import AdminQuestionPaperCreator from "../components/AdminQuestionPaperCreator";
import WhatsAppChatBox from "../components/WhatsAppChatBox";
import api, { downloadAuthorizedFile, openAuthorizedPdf, resolveAssetUrl } from "../api/client";

const REPORT_LIST = [
  { id: "overall_students", label: "1. Overall Student Report" },
  { id: "class_wise_students", label: "2. Class-wise Student Report" },
  { id: "student_attendance", label: "3. Student Attendance Report" },
  { id: "absent_students", label: "4. Absent Student Report" },
  { id: "overall_attendance_percentage", label: "5. Overall Attendance Percentage Report" },
  { id: "examination_timetable", label: "6. Examination Timetable" },
  { id: "examination_results", label: "7. Subject-wise Examination Results" },
  { id: "overall_student_results", label: "8. Standard Overall Student Result Ledger (Seal & Rank)" },
  { id: "individual_marks_card", label: "9. Individual Marks Card (PDF)", pdfOnly: true },
  { id: "class_wise_performance", label: "10. Class-wise Performance" },
  { id: "teacher_report", label: "11. Teacher Report" },
];

export default function AdminPortal() {
  const [tab, setTab] = useState("dashboard");
  const [dash, setDash] = useState(null);
  const [students, setStudents] = useState([]);
  const [teachers, setTeachers] = useState([]);
  const [classes, setClasses] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [exams, setExams] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [publishDispatches, setPublishDispatches] = useState([]);
  const [groupSummary, setGroupSummary] = useState("");
  const [announcements, setAnnouncements] = useState([]);
  const [notifData, setNotifData] = useState({ mode: {}, notifications: [] });
  const [settings, setSettings] = useState(null);
  const [auditLogs, setAuditLogs] = useState([]);
  const [teacherAtt, setTeacherAtt] = useState([]);

  const [toast, setToast] = useState({ type: "", text: "" });
  const [searchTerm, setSearchTerm] = useState("");
  const [classFilter, setClassFilter] = useState("");

  // Modals / Forms
  const [studentModal, setStudentModal] = useState(false);
  const [editingStudent, setEditingStudent] = useState(null);
  const [studentForm, setStudentForm] = useState({
    student_name: "",
    date_of_birth: "",
    gender: "Male",
    class_id: "",
    section: "A",
    address: "",
    student_phone: "",
    parent_name: "",
    parent_phone: "",
    assigned_teacher_id: "",
    total_fees: "",
    student_password: "",
    parent_password: "",
  });
  const [historyModal, setHistoryModal] = useState(null);
  const [credentialsModal, setCredentialsModal] = useState(null);

  const [teacherForm, setTeacherForm] = useState({
    teacher_name: "",
    username: "",
    password: "",
    phone: "",
    email: "",
    qualification: "",
    specialization: "",
  });
  const [assignForm, setAssignForm] = useState({ teacher_id: "", class_id: "", subject_id: "", is_class_teacher: false });
  const [tAttForm, setTAttForm] = useState({ teacher_id: "", attendance_date: new Date().toISOString().slice(0, 10), status: "PRESENT", remarks: "" });

  const [classForm, setClassForm] = useState({ grade_level: 1, name: "Class 1", section: "B", capacity: 40, tuition_fee: 0 });
  const [subjectForm, setSubjectForm] = useState({ name: "", code: "", description: "" });
  const [classSubjForm, setClassSubjForm] = useState({ class_id: "", subject_ids: [] });

  const [paymentModal, setPaymentModal] = useState(null);
  const [paymentForm, setPaymentForm] = useState({ amount: "", payment_mode: "UPI", reference_number: "", remarks: "" });

  const [examForm, setExamForm] = useState({
    name: "",
    class_id: "",
    exam_type: "UNIT_TEST",
    start_date: "",
    end_date: "",
    instructions: "",
    subjects: [{ subject_id: "", exam_date: "", start_time: "10:00 AM", duration_minutes: 90, max_marks: 100, passing_marks: 35 }],
  });

  const [rejectReasonMap, setRejectReasonMap] = useState({});
  const [notifFilter, setNotifFilter] = useState("ALL");
  const [testGatewayPhone, setTestGatewayPhone] = useState("");
  const [feeData, setFeeData] = useState({ student_fees: [], pending_collections: [], payments: [] });
  const [feeDispatches, setFeeDispatches] = useState([]);
  const [salaryData, setSalaryData] = useState({ teachers: [], payouts: [] });
  const [salaryForm, setSalaryForm] = useState({
    teacher_id: "",
    payout_id: null,
    month_label: new Date().toLocaleDateString("en-US", { month: "long", year: "numeric" }),
    base_salary: "",
    bonus: "0",
    deductions: "0",
    payment_mode: "BANK_TRANSFER",
    transaction_reference: "",
    remarks: "",
  });
  const [lastSalaryResult, setLastSalaryResult] = useState(null);
  const [annForm, setAnnForm] = useState({
    title: "",
    category: "NOTICE",
    reference_number: "",
    is_official_circular: true,
    send_pdf_notifications: false,
    class_id: "",
    content: "",
    event_date: "",
    target_audience: "PUBLIC",
    is_featured: false,
    image_path: "",
  });
  const [notifForm, setNotifForm] = useState({ notification_type: "ANNOUNCEMENT", channel: "SMS", class_id: "", message: "" });
  const [reportFilters, setReportFilters] = useState({ class_id: "", student_id: "", examination_id: "", subject_id: "", start_date: "", end_date: "" });
  const [staffAccounts, setStaffAccounts] = useState([]);
  const [staffForm, setStaffForm] = useState({ full_name: "", username: "", phone: "", email: "", password: "" });
  const [adminPapers, setAdminPapers] = useState([]);
  const [previewQp, setPreviewQp] = useState(null);
  const [qpDispatches, setQpDispatches] = useState([]);
  const [qpGroupResult, setQpGroupResult] = useState(null);
  const [qpPhoneMap, setQpPhoneMap] = useState({});
  const [revals, setRevals] = useState([]);
  const [certificates, setCertificates] = useState([]);
  const [certRemarksMap, setCertRemarksMap] = useState({});
  const [certDispatches, setCertDispatches] = useState([]);
  const [circDispatches, setCircDispatches] = useState([]);
  const [delType, setDelType] = useState("student");
  const [delRecords, setDelRecords] = useState([]);
  const [delRecordId, setDelRecordId] = useState("");
  const [delLoading, setDelLoading] = useState(false);
  const [selectedStudentIds, setSelectedStudentIds] = useState([]);
  const [selectedDelIds, setSelectedDelIds] = useState([]);
  const [delSearch, setDelSearch] = useState("");
  const [bulkDeleting, setBulkDeleting] = useState(false);
  const [wipeModalOpen, setWipeModalOpen] = useState(false);
  const [wipeKeepClasses, setWipeKeepClasses] = useState(true);
  const [wipeBusy, setWipeBusy] = useState(false);
  const [chatThreads, setChatThreads] = useState([]);
  const [selectedChatTeacher, setSelectedChatTeacher] = useState(null);
  const [selectedChatMessages, setSelectedChatMessages] = useState([]);
  const [adminChatDraft, setAdminChatDraft] = useState("");
  const [sendingAdminChat, setSendingAdminChat] = useState(false);
  const [credQuery, setCredQuery] = useState("");
  const [credLoading, setCredLoading] = useState(false);
  const [credResult, setCredResult] = useState(null);
  const [issuedCredMap, setIssuedCredMap] = useState({});
  const [credPdfFilter, setCredPdfFilter] = useState({
    scope: "students_parents",
    class_id: "",
    teacher_id: "",
    reset_passwords: true,
  });
  const [credPdfBusy, setCredPdfBusy] = useState(false);
  const [inquiries, setInquiries] = useState([]);
  const [partnerAccounts, setPartnerAccounts] = useState([]);
  const [partnerForm, setPartnerForm] = useState({ college_name: "", username: "", phone: "", email: "", password: "" });
  const [partnerTargetMap, setPartnerTargetMap] = useState({});
  const [partnerCreds, setPartnerCreds] = useState(null);
  const [partnerDispatchResult, setPartnerDispatchResult] = useState(null);
  const [adminSchemeModal, setAdminSchemeModal] = useState(null);
  const [savingAdminScheme, setSavingAdminScheme] = useState(false);
  const [qpdsScheduleMap, setQpdsScheduleMap] = useState({});

  const notify = (text, type = "success") => {
    setToast({ type, text });
    setTimeout(() => setToast({ type: "", text: "" }), 5000);
  };

  const loadAll = async () => {
    try {
      const [dRes, sRes, tRes, cRes, subRes, exRes, apRes, anRes, nRes, setRes, fRes, salRes, stfRes, qpRes, rvRes, certRes, chatRes, prtRes, inqRes] = await Promise.all([
        api.get("/api/admin/dashboard"),
        api.get("/api/admin/students"),
        api.get("/api/admin/teachers"),
        api.get("/api/admin/classes"),
        api.get("/api/admin/subjects"),
        api.get("/api/admin/examinations"),
        api.get("/api/admin/result-approvals"),
        api.get("/api/admin/announcements"),
        api.get("/api/admin/notifications"),
        api.get("/api/admin/settings"),
        api.get("/api/admin/fees").catch(() => ({ data: { student_fees: [], pending_collections: [], payments: [] } })),
        api.get("/api/admin/salaries").catch(() => ({ data: { teachers: [], payouts: [] } })),
        api.get("/api/admin/staff").catch(() => ({ data: [] })),
        api.get("/api/admin/question-papers").catch(() => ({ data: [] })),
        api.get("/api/admin/revaluations").catch(() => ({ data: [] })),
        api.get("/api/admin/certificates").catch(() => ({ data: [] })),
        api.get("/api/admin/chats").catch(() => ({ data: [] })),
        api.get("/api/admin/partners").catch(() => ({ data: [] })),
        api.get("/api/admin/inquiries").catch(() => ({ data: [] })),
      ]);
      setDash(dRes.data);
      setStudents(sRes.data);
      setTeachers(tRes.data);
      setClasses(cRes.data);
      setSubjects(subRes.data);
      setExams(exRes.data);
      setApprovals(apRes.data);
      setAnnouncements(anRes.data);
      setNotifData(nRes.data);
      setSettings(setRes.data);
      setFeeData(fRes.data || { student_fees: [], pending_collections: [], payments: [] });
      setSalaryData(salRes.data || { teachers: [], payouts: [] });
      setStaffAccounts(stfRes.data || []);
      setAdminPapers(qpRes.data || []);
      setRevals(rvRes.data || []);
      setCertificates(certRes.data || []);
      setPartnerAccounts(prtRes.data || []);
      setInquiries(inqRes.data || []);
      const threads = chatRes.data || [];
      setChatThreads(threads);
      if (!selectedChatTeacher && threads.length > 0) {
        openTeacherChat(threads[0]);
      }
    } catch (e) {
      notify(e.response?.data?.detail || "Error loading admin data", "error");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const loadDeleteRecords = async (rtype = delType) => {
    setDelLoading(true);
    try {
      const r = await api.get(`/api/admin/records?record_type=${encodeURIComponent(rtype)}`);
      const list = r.data || [];
      setDelRecords(list);
      setDelRecordId(list[0] ? String(list[0].id) : "");
      setSelectedDelIds([]);
    } catch {
      setDelRecords([]);
      setDelRecordId("");
    } finally {
      setDelLoading(false);
    }
  };

  const handleWipeAllPortalData = async () => {
    setWipeBusy(true);
    try {
      const res = await api.post("/api/admin/records/wipe-all", {
        confirm_phrase: "DELETE EVERYTHING",
        keep_classes_subjects: wipeKeepClasses,
      });
      setWipeModalOpen(false);
      setSelectedStudentIds([]);
      setSelectedDelIds([]);
      setDelRecords([]);
      setDelRecordId("");
      setSelectedChatTeacher(null);
      setSelectedChatMessages([]);
      setCredResult(null);
      notify(res.data.message);
      await loadAll();
      if (tab === "delete_records") {
        await loadDeleteRecords(delType);
      }
      if (tab === "settings") {
        api.get("/api/admin/audit-logs").then((r) => setAuditLogs(r.data)).catch(() => {});
      }
    } catch (err) {
      notify(err.response?.data?.detail || "Could not wipe portal data.", "error");
    } finally {
      setWipeBusy(false);
    }
  };

  useEffect(() => {
    if (tab === "settings") {
      api.get("/api/admin/audit-logs").then((r) => setAuditLogs(r.data)).catch(() => {});
    }
    if (tab === "teachers") {
      api.get("/api/admin/teacher-attendance").then((r) => setTeacherAtt(r.data)).catch(() => {});
    }
    if (tab === "delete_records") {
      loadDeleteRecords(delType);
    }
  }, [tab, delType]);

  useEffect(() => {
    if (tab !== "chats") return undefined;
    const poll = async () => {
      try {
        const r = await api.get("/api/admin/chats");
        setChatThreads(r.data || []);
        if (selectedChatTeacher?.teacher_id) {
          const mr = await api.get(`/api/admin/chats/${selectedChatTeacher.teacher_id}`);
          setSelectedChatMessages(mr.data.messages || []);
        }
      } catch {}
    };
    poll();
    const timer = setInterval(poll, 3500);
    return () => clearInterval(timer);
  }, [tab, selectedChatTeacher?.teacher_id]);

  const openTeacherChat = async (thread) => {
    setSelectedChatTeacher(thread);
    try {
      const r = await api.get(`/api/admin/chats/${thread.teacher_id}`);
      setSelectedChatMessages(r.data.messages || []);
      setChatThreads((prev) =>
        prev.map((x) => (x.teacher_id === thread.teacher_id ? { ...x, unread_count: 0 } : x))
      );
    } catch {}
  };

  const sendAdminChatReply = async (textOverride = null) => {
    const msg = (textOverride ?? adminChatDraft).trim();
    if (!msg || !selectedChatTeacher || sendingAdminChat) return;
    setAdminChatDraft("");
    setSendingAdminChat(true);
    try {
      const r = await api.post(`/api/admin/chats/${selectedChatTeacher.teacher_id}/reply`, { message: msg });
      setSelectedChatMessages((prev) => [...prev, r.data]);
      setChatThreads((prev) =>
        prev.map((x) =>
          x.teacher_id === selectedChatTeacher.teacher_id
            ? { ...x, last_message: r.data.message, last_time_label: r.data.time_label, total_messages: (x.total_messages || 0) + 1 }
            : x
        )
      );
    } catch (e) {
      notify(e.response?.data?.detail || "Could not send reply.", "error");
    } finally {
      setSendingAdminChat(false);
    }
  };

  const sendAdminChatFile = async (file, caption = "") => {
    if (!file || !selectedChatTeacher || sendingAdminChat) return;
    setSendingAdminChat(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("message", (caption || "").trim());
      const r = await api.post(`/api/admin/chats/${selectedChatTeacher.teacher_id}/upload`, fd);
      setSelectedChatMessages((prev) => [...prev, r.data]);
      setAdminChatDraft("");
      notify(`Sent '${file.name}' to ${selectedChatTeacher.teacher_name}!`);
    } catch (e) {
      notify(e.response?.data?.detail || "Could not upload file.", "error");
    } finally {
      setSendingAdminChat(false);
    }
  };

  const sendAdminChatQuiz = async (quiz, caption = "") => {
    if (!quiz?.id || !selectedChatTeacher || sendingAdminChat) return;
    setSendingAdminChat(true);
    try {
      const r = await api.post(`/api/admin/chats/${selectedChatTeacher.teacher_id}/reply`, {
        message: (caption || "").trim(),
        quiz_paper_id: Number(quiz.id),
      });
      setSelectedChatMessages((prev) => [...prev, r.data]);
      setAdminChatDraft("");
      notify(`Shared quiz '${quiz.title}' in chat!`);
    } catch (e) {
      notify(e.response?.data?.detail || "Could not send quiz.", "error");
    } finally {
      setSendingAdminChat(false);
    }
  };

  const downloadAdminChatAttachment = async (m) => {
    if (!m?.attachment_url) return;
    try {
      await openAuthorizedPdf(m.attachment_url, m.attachment_name || `chat_file_${m.id}`);
    } catch (e) {
      notify(e.parsedMessage || e.response?.data?.detail || "Could not open attachment.", "error");
    }
  };

  const pendingCount = approvals.filter((a) => a.status === "PENDING").length;
  const pendingFeeCount = (feeData.pending_collections || []).length;
  const pendingSalaryCount = (salaryData.payouts || []).filter((p) => p.status === "PENDING").length;
  const pendingCertCount = certificates.filter((c) => c.status === "PENDING").length;
  const pendingRevalCount = revals.filter((r) => r.status === "PENDING").length;
  const handleDownloadCredentialsPdf = async (override = {}) => {
    setCredPdfBusy(true);
    try {
      const cfg = { ...credPdfFilter, ...override };
      const res = await api.post(
        "/api/admin/credentials/pdf",
        {
          scope: cfg.scope || "students_parents",
          class_id: cfg.class_id ? Number(cfg.class_id) : null,
          teacher_id: cfg.teacher_id ? Number(cfg.teacher_id) : null,
          reset_passwords: Boolean(cfg.reset_passwords),
        },
        { responseType: "blob" }
      );
      const blob = new Blob([res.data], { type: "application/pdf" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "AK_Portal_Credentials_Sheet.pdf";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
      notify("All matched Portal Login Credentials downloaded in PDF!");
    } catch (err) {
      notify(err.response?.data?.detail || "Could not generate Credentials PDF (check matching records).", "error");
    } finally {
      setCredPdfBusy(false);
    }
  };

  const handleShareCredentialsPdfInChat = async (targetTeacherId) => {
    const tid = Number(targetTeacherId || credPdfFilter.teacher_id || selectedChatTeacher?.teacher_id || 0);
    if (!tid) {
      notify("Select a Teacher first to send the Credentials PDF in Live Chat.", "error");
      return;
    }
    setCredPdfBusy(true);
    try {
      const res = await api.post(`/api/admin/chats/${tid}/share-credentials-pdf`, {
        scope: credPdfFilter.scope || "students_parents",
        class_id: credPdfFilter.class_id ? Number(credPdfFilter.class_id) : null,
        teacher_id: credPdfFilter.teacher_id ? Number(credPdfFilter.teacher_id) : tid,
        reset_passwords: Boolean(credPdfFilter.reset_passwords),
      });
      notify(`Shared Credentials PDF (${res.data.account_count} accounts) directly in Teacher Live Chat!`);
      if (selectedChatTeacher?.teacher_id === tid) {
        await openTeacherChat(selectedChatTeacher);
      } else {
        const thr = chatThreads.find((x) => x.teacher_id === tid);
        if (thr) await openTeacherChat(thr);
      }
      const chatListRes = await api.get("/api/admin/chats").catch(() => ({ data: [] }));
      setChatThreads(chatListRes.data || []);
    } catch (err) {
      notify(err.response?.data?.detail || "Could not send Credentials PDF to Teacher chat.", "error");
    } finally {
      setCredPdfBusy(false);
    }
  };

  const unreadChatCount = chatThreads.reduce((acc, t) => acc + (t.unread_count || 0), 0);
  const newInquiriesCount = inquiries.filter((iq) => iq.status === "NEW").length;

  const navItems = [
    { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { id: "students", label: "Students", icon: Users },
    { id: "teachers", label: "Teachers", icon: UserCheck },
    { id: "classes", label: "Classes & Subjects", icon: BookOpen },
    { id: "examinations", label: "Examinations", icon: Calendar },
    { id: "approvals", label: "Result Approvals", icon: CheckSquare, badge: pendingCount },
    { id: "revaluations", label: "Revaluation & Scanned Copy", icon: RefreshCw, badge: pendingRevalCount },
    { id: "certificates", label: "Certificates", icon: Award, badge: pendingCertCount },
    { id: "fees", label: "Fee Approvals & Receipts", icon: IndianRupee, badge: pendingFeeCount },
    { id: "salaries", label: "Faculty Salaries", icon: Landmark, badge: pendingSalaryCount },
    { id: "papers", label: "QP Creator & Dispatch", icon: ShieldCheck, badge: adminPapers.length },
    { id: "chats", label: "Teacher Support Chat", icon: MessageSquare, badge: unreadChatCount },
    { id: "notifications", label: "Alerts & Parent Enquiries", icon: Bell, badge: newInquiriesCount },
    { id: "announcements", label: "Official Circulars & News", icon: Megaphone },
    { id: "reports", label: "PDF & Excel Reports", icon: FileSpreadsheet },
    { id: "delete_records", label: "Delete Any Record", icon: Trash2 },
    { id: "settings", label: "Settings & Audit", icon: Settings },
    { id: "guide", label: "How to Use Guide", icon: HelpCircle },
  ];

  // Handlers
  const handleSaveStudent = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        ...studentForm,
        class_id: Number(studentForm.class_id),
        date_of_birth: studentForm.date_of_birth || null,
        assigned_teacher_id: studentForm.assigned_teacher_id ? Number(studentForm.assigned_teacher_id) : null,
        total_fees: studentForm.total_fees !== "" ? Number(studentForm.total_fees) : null,
        student_password: studentForm.student_password || null,
        parent_password: studentForm.parent_password || null,
      };
      if (editingStudent) {
        await api.put(`/api/admin/students/${editingStudent.id}`, payload);
        notify("Student record updated.");
      } else {
        const res = await api.post("/api/admin/students", payload);
        setCredentialsModal({
          title: `Portal Login Details — ${res.data.student_name} (${res.data.student_code})`,
          type: "student_parent",
          data: res.data.generated_credentials,
        });
        notify(`Student ${res.data.student_code} registered with unique portal credentials.`);
      }
      setStudentModal(false);
      setEditingStudent(null);
      loadAll();
    } catch (err) {
      notify(err.response?.data?.detail || "Failed to save student.", "error");
    }
  };

  const handleDeleteStudent = async (st) => {
    if (!window.confirm(`Permanently delete student ${st.student_name} (${st.student_code}) from the database?`)) return;
    try {
      const res = await api.delete(`/api/admin/students/${st.id}?hard_delete=true`);
      notify(res.data?.message || `Student ${st.student_code} deleted.`);
      loadAll();
    } catch (err) {
      notify(err.response?.data?.detail || "Delete failed.", "error");
    }
  };

  const handlePhotoUpload = async (studentId, file) => {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      await api.post(`/api/admin/students/${studentId}/photo`, fd);
      notify("Student photograph uploaded.");
      loadAll();
    } catch (err) {
      notify(err.response?.data?.detail || "Photo upload failed.", "error");
    }
  };

  const handleRecordPayment = async (e) => {
    e.preventDefault();
    try {
      const res = await api.post("/api/admin/payments", {
        student_id: paymentModal.student_id,
        amount: Number(paymentForm.amount),
        payment_mode: paymentForm.payment_mode,
        reference_number: paymentForm.reference_number || null,
        idempotency_key: `PAY-${paymentModal.student_id}-${Date.now()}`,
        remarks: paymentForm.remarks,
      });
      notify(`Payment recorded! Receipt ${res.data.receipt_number}`);
      setPaymentModal(null);
      setPaymentForm({ amount: "", payment_mode: "UPI", reference_number: "", remarks: "" });
      loadAll();
    } catch (err) {
      notify(err.response?.data?.detail || "Payment recording failed.", "error");
    }
  };

  const handleCreateExam = async (e) => {
    e.preventDefault();
    try {
      await api.post("/api/admin/examinations", {
        ...examForm,
        class_id: Number(examForm.class_id),
        subjects: examForm.subjects.map((s) => ({
          ...s,
          subject_id: Number(s.subject_id),
          duration_minutes: Number(s.duration_minutes),
          max_marks: Number(s.max_marks),
          passing_marks: Number(s.passing_marks),
        })),
      });
      notify("Examination & timetable created.");
      setExamForm({
        name: "",
        class_id: "",
        exam_type: "UNIT_TEST",
        start_date: "",
        end_date: "",
        instructions: "",
        subjects: [{ subject_id: "", exam_date: "", start_time: "10:00 AM", duration_minutes: 90, max_marks: 100, passing_marks: 35 }],
      });
      loadAll();
    } catch (err) {
      notify(err.response?.data?.detail || "Failed to create examination.", "error");
    }
  };

  const handleReviewApproval = async (approvalId, action) => {
    try {
      const res = await api.post(`/api/admin/result-approvals/${approvalId}/review`, {
        action,
        rejection_reason: rejectReasonMap[approvalId] || "",
        send_notifications: true,
      });
      setPublishDispatches(res.data.dispatches || []);
      setGroupSummary("");
      notify(res.data.message);
      loadAll();
    } catch (err) {
      notify(err.response?.data?.detail || "Review failed.", "error");
    }
  };

  const handlePublishAllPending = async () => {
    try {
      const res = await api.post("/api/admin/result-approvals/publish-all", {
        send_notifications: true,
      });
      setPublishDispatches(res.data.dispatches || []);
      setGroupSummary(res.data.group_summary || "");
      notify(res.data.message);
      loadAll();
    } catch (err) {
      notify(err.response?.data?.detail || "No pending results to publish.", "error");
    }
  };

  const handleDownloadReport = async (reportId, format) => {
    try {
      const params = new URLSearchParams({ format });
      Object.entries(reportFilters).forEach(([k, v]) => {
        if (v) params.append(k, v);
      });
      if (format === "pdf") {
        await openAuthorizedPdf(
          `/api/admin/reports/${reportId}?${params.toString()}`,
          `AKTP_${reportId}.pdf`
        );
      } else {
        await downloadAuthorizedFile(
          `/api/admin/reports/${reportId}?${params.toString()}`,
          `AKTP_${reportId}.${format}`
        );
      }
    } catch (err) {
      notify(err.response?.data?.detail || "Could not generate report. Check required filters.", "error");
    }
  };

  const filteredStudents = students.filter((s) => {
    const matchesSearch =
      !searchTerm ||
      s.student_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      s.student_code.toLowerCase().includes(searchTerm.toLowerCase()) ||
      s.parent_name.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesClass = !classFilter || String(s.class_id) === String(classFilter);
    return matchesSearch && matchesClass;
  });

  return (
    <PortalLayout
      title="Administrator Portal"
      subtitle="AKTP PORTAL — Complete Control Center"
      navItems={navItems}
      activeTab={tab}
      onSelectTab={setTab}
    >
      {toast.text && (
        <div
          className={`mb-4 px-4 py-3 rounded-xl text-sm font-medium border ${
            toast.type === "error"
              ? "bg-red-50 text-red-700 border-red-200"
              : "bg-emerald-50 text-emerald-800 border-emerald-200"
          }`}
        >
          {toast.text}
        </div>
      )}

      {/* DASHBOARD */}
      {tab === "dashboard" && dash && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
            {[
              { label: "Total Students", val: dash.cards.total_students, color: "border-royal-500" },
              { label: "Total Teachers", val: dash.cards.total_teachers, color: "border-navy-900" },
              { label: "Total Classes", val: dash.cards.total_classes, color: "border-indigo-500" },
              { label: "Today's Attendance", val: `${dash.cards.today_attendance_present}/${dash.cards.today_attendance_total} (${dash.cards.today_attendance_pct}%)`, color: "border-sky-600" },
              { label: "Overall Attendance %", val: `${dash.cards.overall_attendance_pct}%`, color: "border-teal-600" },
              { label: "Upcoming Examinations", val: dash.cards.upcoming_examinations, color: "border-purple-600" },
              { label: "Published Results", val: dash.cards.published_results, color: "border-emerald-700" },
              { label: "Pending Result Approvals", val: dash.cards.pending_result_approvals, color: "border-red-600" },
              { label: "Active Practice Tests", val: dash.cards.active_practice_tests, color: "border-gold-500" },
              { label: "Parent Enquiries (New)", val: `${newInquiriesCount} / ${inquiries.length}`, color: "border-emerald-600", clickTab: "notifications" },
            ].map((card) => (
              <div
                key={card.label}
                onClick={card.clickTab ? () => setTab(card.clickTab) : undefined}
                className={`bg-white rounded-2xl p-4 shadow-sm border-l-4 ${card.color} ${card.clickTab ? "cursor-pointer hover:bg-slate-50" : ""}`}
              >
                <div className="text-xs font-semibold text-slate-500 uppercase">{card.label}</div>
                <div className="text-xl sm:text-2xl font-extrabold text-navy-900 mt-1">{card.val}</div>
              </div>
            ))}
          </div>

          <div className="grid lg:grid-cols-2 gap-6">

            <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200">
              <h3 className="font-bold text-navy-900 mb-3 text-sm">Student Enrollment Growth</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={dash.charts.enrollment_growth}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="month" fontSize={11} />
                    <YAxis fontSize={11} />
                    <Tooltip />
                    <Line type="monotone" dataKey="students" stroke="#0A2463" strokeWidth={3} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200">
              <h3 className="font-bold text-navy-900 mb-3 text-sm">Daily Attendance Statistics</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dash.charts.attendance_stats}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="date" fontSize={10} />
                    <YAxis fontSize={11} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="present" fill="#059669" />
                    <Bar dataKey="absent" fill="#DC2626" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200">
              <h3 className="font-bold text-navy-900 mb-3 text-sm">Examination & Subject Performance (%)</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dash.charts.subject_wise_performance}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="subject" fontSize={11} />
                    <YAxis domain={[0, 100]} fontSize={11} />
                    <Tooltip />
                    <Bar dataKey="average_pct" name="Avg %" fill="#D4AF37" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200">
              <h3 className="font-bold text-navy-900 mb-3 text-sm">Class-Wise Published Results (%)</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dash.charts.class_wise_results}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="class_name" fontSize={11} />
                    <YAxis domain={[0, 100]} fontSize={11} />
                    <Tooltip />
                    <Bar dataKey="average_pct" name="Avg %" fill="#0A2463" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200">
              <h3 className="font-bold text-navy-900 mb-3 text-sm">Exam-Wise Average Performance (%)</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dash.charts.exam_performance}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="exam" fontSize={11} />
                    <YAxis domain={[0, 100]} fontSize={11} />
                    <Tooltip />
                    <Bar dataKey="average_pct" name="Avg %" fill="#2563EB" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* STUDENTS */}
      {tab === "students" && (
        <div className="space-y-4">
          <div className="bg-white rounded-2xl p-4 shadow-sm border border-slate-200 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2 flex-1">
              <input
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search by Student ID (AK001), name, or parent..."
                className="rounded-xl border border-slate-300 px-3.5 py-2 text-sm min-w-[240px]"
              />
              <select
                value={classFilter}
                onChange={(e) => setClassFilter(e.target.value)}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">All Classes</option>
                {classes.map((c) => (
                  <option key={c.id} value={c.id}>{c.name} ({c.section})</option>
                ))}
              </select>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={credPdfBusy}
                onClick={() => handleDownloadCredentialsPdf({ scope: "students_parents", class_id: classFilter || "" })}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs sm:text-sm font-semibold disabled:opacity-60"
              >
                <Download className="w-4 h-4" /> All Credentials PDF
              </button>
              <button
                onClick={() => {
                  setEditingStudent(null);
                  setStudentForm({
                    student_name: "",
                    date_of_birth: "",
                    gender: "Male",
                    class_id: classes[0]?.id || "",
                    section: "A",
                    address: "",
                    student_phone: "",
                    parent_name: "",
                    parent_phone: "",
                    assigned_teacher_id: "",
                    total_fees: "",
                    student_password: "",
                    parent_password: "",
                  });
                  setStudentModal(true);
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-navy-900 hover:bg-royal-600 text-white text-sm font-semibold"
              >
                <Plus className="w-4 h-4" /> Add Student (Auto AK ID)
              </button>
            </div>
          </div>

          <div className="bg-red-50/70 border border-red-200 rounded-2xl px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex flex-wrap items-center gap-3">
              <label className="inline-flex items-center gap-2 font-bold text-navy-900 cursor-pointer">
                <input
                  type="checkbox"
                  checked={
                    filteredStudents.length > 0 &&
                    filteredStudents.every((s) => selectedStudentIds.includes(s.id))
                  }
                  onChange={(e) => {
                    if (e.target.checked) {
                      setSelectedStudentIds(filteredStudents.map((s) => s.id));
                    } else {
                      setSelectedStudentIds([]);
                    }
                  }}
                />
                Select All Visible ({filteredStudents.length})
              </label>
              <span className="font-semibold text-slate-600">
                {selectedStudentIds.length} Selected
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {selectedStudentIds.length > 0 && (
                <button
                  type="button"
                  onClick={() => setSelectedStudentIds([])}
                  className="px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-slate-700 font-semibold"
                >
                  Clear Selection
                </button>
              )}
              <button
                type="button"
                disabled={selectedStudentIds.length === 0 || bulkDeleting}
                onClick={async () => {
                  if (
                    !window.confirm(
                      `Permanently DELETE ${selectedStudentIds.length} selected student(s) and all their marks, fees, receipts, and attendance?`
                    )
                  )
                    return;
                  setBulkDeleting(true);
                  try {
                    const res = await api.post("/api/admin/records/bulk-delete", {
                      record_type: "student",
                      ids: selectedStudentIds,
                      delete_all: false,
                    });
                    notify(res.data.message);
                    setSelectedStudentIds([]);
                    await loadAll();
                  } catch (err) {
                    notify(err.response?.data?.detail || "Bulk student deletion failed.", "error");
                  } finally {
                    setBulkDeleting(false);
                  }
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white font-bold disabled:opacity-50"
              >
                <Trash2 className="w-3.5 h-3.5" /> Delete Selected ({selectedStudentIds.length})
              </button>
              <button
                type="button"
                disabled={students.length === 0 || bulkDeleting}
                onClick={async () => {
                  if (
                    !window.confirm(
                      `WARNING: Permanently DELETE ALL ${students.length} students and their academic records from the database? This cannot be undone.`
                    )
                  )
                    return;
                  setBulkDeleting(true);
                  try {
                    const res = await api.post("/api/admin/records/bulk-delete", {
                      record_type: "student",
                      ids: [],
                      delete_all: true,
                    });
                    notify(res.data.message);
                    setSelectedStudentIds([]);
                    await loadAll();
                  } catch (err) {
                    notify(err.response?.data?.detail || "Delete all students failed.", "error");
                  } finally {
                    setBulkDeleting(false);
                  }
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-red-900 hover:bg-black text-white font-bold disabled:opacity-50"
              >
                <Trash2 className="w-3.5 h-3.5" /> Delete ALL Students
              </button>
            </div>
          </div>

          <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-navy-900 text-white text-xs uppercase">
                <tr>
                  <th className="p-3 text-center w-10">
                    <input
                      type="checkbox"
                      aria-label="Select All Students"
                      checked={
                        filteredStudents.length > 0 &&
                        filteredStudents.every((s) => selectedStudentIds.includes(s.id))
                      }
                      onChange={(e) => {
                        if (e.target.checked) {
                          setSelectedStudentIds(filteredStudents.map((s) => s.id));
                        } else {
                          setSelectedStudentIds([]);
                        }
                      }}
                    />
                  </th>
                  <th className="p-3 text-left">ID</th>
                  <th className="p-3 text-left">Student</th>
                  <th className="p-3 text-left">Class</th>
                  <th className="p-3 text-left">Parent & Phone</th>
                  <th className="p-3 text-left">Student Phone</th>
                  <th className="p-3 text-center">Status</th>
                  <th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {filteredStudents.map((st) => (
                  <tr key={st.id} className={`hover:bg-blue-50/40 ${selectedStudentIds.includes(st.id) ? "bg-red-50/50" : ""}`}>
                    <td className="p-3 text-center">
                      <input
                        type="checkbox"
                        checked={selectedStudentIds.includes(st.id)}
                        onChange={(e) => {
                          if (e.target.checked) {
                            setSelectedStudentIds((prev) => (prev.includes(st.id) ? prev : [...prev, st.id]));
                          } else {
                            setSelectedStudentIds((prev) => prev.filter((x) => x !== st.id));
                          }
                        }}
                      />
                    </td>
                    <td className="p-3 font-mono font-bold text-royal-700">{st.student_code}</td>
                    <td className="p-3">
                      <div className="flex items-center gap-2.5">
                        {st.photo_path ? (
                          <img src={resolveAssetUrl(st.photo_path)} alt={st.student_name} className="w-8 h-8 rounded-full object-cover" />
                        ) : (
                          <div className="w-8 h-8 rounded-full bg-blue-100 text-navy-900 font-bold flex items-center justify-center text-xs">
                            {st.student_name.slice(0, 2).toUpperCase()}
                          </div>
                        )}
                        <div>
                          <div className="font-semibold text-navy-900">{st.student_name}</div>
                          <div className="text-xs text-slate-500">{st.gender || "-"}</div>
                        </div>
                      </div>
                    </td>
                    <td className="p-3">{st.class_name} ({st.section})</td>
                    <td className="p-3">
                      <div className="font-medium">{st.parent_name}</div>
                      <div className="text-xs text-slate-500">{st.parent_phone}</div>
                    </td>
                    <td className="p-3 text-xs font-mono text-slate-700">
                      {st.student_phone || st.parent_phone || "-"}
                    </td>
                    <td className="p-3 text-center">
                      <span className={`px-2 py-0.5 rounded-full text-xs font-bold ${st.is_active ? "bg-emerald-100 text-emerald-800" : "bg-red-100 text-red-700"}`}>
                        {st.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="p-3 text-right space-x-1 whitespace-nowrap">
                      <button
                        onClick={async () => {
                          const r = await api.get(`/api/admin/students/${st.id}/history`);
                          setHistoryModal(r.data);
                        }}
                        className="p-1.5 rounded-lg bg-blue-50 text-royal-600 hover:bg-blue-100"
                        title="View Academic History"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => {
                          setEditingStudent(st);
                          setStudentForm({
                            student_name: st.student_name,
                            date_of_birth: st.date_of_birth || "",
                            gender: st.gender || "Male",
                            class_id: st.class_id,
                            section: st.section,
                            address: st.address || "",
                            student_phone: st.student_phone || "",
                            parent_name: st.parent_name,
                            parent_phone: st.parent_phone,
                            total_fees: st.total_fees,
                          });
                          setStudentModal(true);
                        }}
                        className="p-1.5 rounded-lg bg-amber-50 text-amber-700 hover:bg-amber-100"
                        title="Edit Student"
                      >
                        <Edit3 className="w-4 h-4" />
                      </button>
                      <label className="inline-block p-1.5 rounded-lg bg-slate-100 text-slate-700 hover:bg-slate-200 cursor-pointer" title="Upload Photo">
                        <Upload className="w-4 h-4" />
                        <input type="file" accept="image/*" className="hidden" onChange={(e) => handlePhotoUpload(st.id, e.target.files?.[0])} />
                      </label>
                      <button
                        onClick={async () => {
                          if (!window.confirm(`Generate new unique login passwords for ${st.student_name} (${st.student_code}) and parent?`)) return;
                          const r = await api.post(`/api/admin/students/${st.id}/reset-credentials`);
                          setCredentialsModal({
                            title: `Updated Login Details — ${st.student_name} (${st.student_code})`,
                            type: "student_parent",
                            data: r.data,
                          });
                        }}
                        className="p-1.5 rounded-lg bg-indigo-50 text-indigo-700 hover:bg-indigo-100"
                        title="Generate Unique Login & Password"
                      >
                        <KeyRound className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => handleDeleteStudent(st)}
                        className="p-1.5 rounded-lg bg-red-50 text-red-600 hover:bg-red-100"
                        title="Permanently Delete Student"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TEACHERS */}
      {tab === "teachers" && (
        <div className="space-y-6">
          <div className="grid lg:grid-cols-2 gap-6">
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                try {
                  const res = await api.post("/api/admin/teachers", teacherForm);
                  setCredentialsModal({
                    title: `Teacher Login Details — ${res.data.teacher_name} (${res.data.teacher_code})`,
                    type: "teacher",
                    data: res.data,
                  });
                  notify(`Teacher ${res.data.teacher_code} created with unique access key.`);
                  setTeacherForm({ teacher_name: "", username: "", password: "", phone: "", email: "", qualification: "", specialization: "" });
                  loadAll();
                } catch (err) {
                  notify(err.response?.data?.detail || "Failed to add teacher.", "error");
                }
              }}
              className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200 space-y-3"
            >
              <h3 className="font-bold text-navy-900">Add New Teacher</h3>
              <div className="grid sm:grid-cols-2 gap-3">
                <input required placeholder="Full Name" value={teacherForm.teacher_name} onChange={(e) => setTeacherForm({ ...teacherForm, teacher_name: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
                <input required placeholder="Login Username" value={teacherForm.username} onChange={(e) => setTeacherForm({ ...teacherForm, username: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
                <input placeholder="Access Key / Password (auto-unique if blank)" value={teacherForm.password} onChange={(e) => setTeacherForm({ ...teacherForm, password: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
                <input required placeholder="Phone Number" value={teacherForm.phone} onChange={(e) => setTeacherForm({ ...teacherForm, phone: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
                <input placeholder="Qualification (e.g. M.Sc., B.Ed.)" value={teacherForm.qualification} onChange={(e) => setTeacherForm({ ...teacherForm, qualification: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
                <input placeholder="Specialization" value={teacherForm.specialization} onChange={(e) => setTeacherForm({ ...teacherForm, specialization: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
              </div>
              <button type="submit" className="px-4 py-2 rounded-xl bg-navy-900 text-white text-sm font-semibold">Add Teacher</button>
            </form>

            <form
              onSubmit={async (e) => {
                e.preventDefault();
                try {
                  await api.post("/api/admin/teacher-assignments", {
                    teacher_id: Number(assignForm.teacher_id),
                    class_id: Number(assignForm.class_id),
                    subject_id: Number(assignForm.subject_id),
                    is_class_teacher: assignForm.is_class_teacher,
                  });
                  notify("Class & subject assigned to teacher.");
                  loadAll();
                } catch (err) {
                  notify(err.response?.data?.detail || "Assignment failed.", "error");
                }
              }}
              className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200 space-y-3"
            >
              <h3 className="font-bold text-navy-900">Assign Class & Subject to Teacher</h3>
              <div className="grid sm:grid-cols-3 gap-3">
                <select required value={assignForm.teacher_id} onChange={(e) => setAssignForm({ ...assignForm, teacher_id: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                  <option value="">Select Teacher</option>
                  {teachers.map((t) => <option key={t.id} value={t.id}>{t.teacher_name}</option>)}
                </select>
                <select required value={assignForm.class_id} onChange={(e) => setAssignForm({ ...assignForm, class_id: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                  <option value="">Select Class</option>
                  {classes.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.section})</option>)}
                </select>
                <select required value={assignForm.subject_id} onChange={(e) => setAssignForm({ ...assignForm, subject_id: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                  <option value="">Select Subject</option>
                  {subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                </select>
              </div>
              <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-600">
                <input type="checkbox" checked={assignForm.is_class_teacher} onChange={(e) => setAssignForm({ ...assignForm, is_class_teacher: e.target.checked })} />
                Class Teacher
              </label>
              <div>
                <button type="submit" className="px-4 py-2 rounded-xl bg-royal-600 text-white text-sm font-semibold">Assign Subject</button>
              </div>
            </form>
          </div>

          <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-navy-900 text-white text-xs uppercase">
                <tr>
                  <th className="p-3 text-left">Code</th>
                  <th className="p-3 text-left">Name</th>
                  <th className="p-3 text-left">Qualification</th>
                  <th className="p-3 text-left">Assignments</th>
                  <th className="p-3 text-center">Status</th>
                  <th className="p-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {teachers.map((t) => (
                  <tr key={t.id}>
                    <td className="p-3 font-mono font-bold text-royal-700">{t.teacher_code}</td>
                    <td className="p-3">
                      <div className="font-semibold text-navy-900">{t.teacher_name}</div>
                      <div className="text-xs text-slate-500">{t.phone} • @{t.username}</div>
                    </td>
                    <td className="p-3 text-xs">{t.qualification}<div className="text-slate-500">{t.specialization}</div></td>
                    <td className="p-3">
                      <div className="flex flex-wrap gap-1.5">
                        {t.assignments.map((a) => (
                          <span key={a.id} className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-blue-50 text-royal-700 text-xs">
                            {a.class_name}: {a.subject_name}
                            <button
                              onClick={async () => {
                                await api.delete(`/api/admin/teacher-assignments/${a.id}`);
                                loadAll();
                              }}
                              className="text-red-500 hover:text-red-700"
                            >
                              ×
                            </button>
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="p-3 text-center">
                      <span className={`px-2 py-0.5 rounded-full text-xs font-bold ${t.is_active ? "bg-emerald-100 text-emerald-800" : "bg-red-100 text-red-700"}`}>
                        {t.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="p-3 text-right space-x-1.5 whitespace-nowrap">
                      <button
                        onClick={async () => {
                          if (!window.confirm(`Generate new unique access key for ${t.teacher_name}?`)) return;
                          const r = await api.post(`/api/admin/teachers/${t.id}/reset-credentials`);
                          setCredentialsModal({
                            title: `Updated Teacher Access Key — ${t.teacher_name}`,
                            type: "teacher",
                            data: r.data,
                          });
                        }}
                        className="px-2.5 py-1 rounded-lg bg-indigo-50 text-indigo-700 text-xs font-semibold"
                      >
                        Reset Key
                      </button>
                      <button
                        onClick={async () => {
                          await api.put(`/api/admin/teachers/${t.id}`, { is_active: !t.is_active });
                          loadAll();
                        }}
                        className="px-3 py-1 rounded-lg border text-xs font-semibold"
                      >
                        {t.is_active ? "Deactivate" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Teacher Attendance */}
          <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200 space-y-4">
            <h3 className="font-bold text-navy-900">Teacher Attendance Register</h3>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                await api.post("/api/admin/teacher-attendance", { ...tAttForm, teacher_id: Number(tAttForm.teacher_id) });
                notify("Teacher attendance saved.");
                const r = await api.get("/api/admin/teacher-attendance");
                setTeacherAtt(r.data);
              }}
              className="flex flex-wrap gap-3"
            >
              <select required value={tAttForm.teacher_id} onChange={(e) => setTAttForm({ ...tAttForm, teacher_id: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                <option value="">Select Teacher</option>
                {teachers.map((t) => <option key={t.id} value={t.id}>{t.teacher_name}</option>)}
              </select>
              <input type="date" value={tAttForm.attendance_date} onChange={(e) => setTAttForm({ ...tAttForm, attendance_date: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
              <select value={tAttForm.status} onChange={(e) => setTAttForm({ ...tAttForm, status: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                <option value="PRESENT">PRESENT</option>
                <option value="ABSENT">ABSENT</option>
                <option value="LEAVE">LEAVE</option>
              </select>
              <input placeholder="Remarks" value={tAttForm.remarks} onChange={(e) => setTAttForm({ ...tAttForm, remarks: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
              <button type="submit" className="px-4 py-2 rounded-lg bg-navy-900 text-white text-sm font-semibold">Mark</button>
            </form>
            <div className="grid sm:grid-cols-3 gap-2 text-xs max-h-72 overflow-y-auto pr-1">
              {teacherAtt.map((r) => (
                <div key={r.id} className="p-2.5 rounded-lg bg-slate-50 border flex justify-between">
                  <span>{r.teacher_name} ({r.attendance_date})</span>
                  <span className="font-bold text-navy-900">{r.status}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Office & Academic Staff Credentials Management */}
          <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200 space-y-4">
            <div>
              <h3 className="font-bold text-navy-900">Office &amp; Academic Staff Accounts</h3>
              <p className="text-xs text-slate-500">Staff credentials manage marks entry, result sheets, confidential QP PDF downloads, and student fee receipts via SMS/WhatsApp.</p>
            </div>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                try {
                  const res = await api.post("/api/admin/staff", {
                    ...staffForm,
                    password: staffForm.password || null,
                    email: staffForm.email || null,
                  });
                  setStaffForm({ full_name: "", username: "", phone: "", email: "", password: "" });
                  setCredentialsModal({
                    title: `Staff Account Created — ${res.data.full_name}`,
                    type: "staff",
                    data: res.data,
                  });
                  loadAll();
                } catch (err) {
                  notify(err.response?.data?.detail || "Could not create staff account.", "error");
                }
              }}
              className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3 text-sm"
            >
              <input required placeholder="Full Name" value={staffForm.full_name} onChange={(e) => setStaffForm({ ...staffForm, full_name: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input required placeholder="Username (e.g. staff2)" value={staffForm.username} onChange={(e) => setStaffForm({ ...staffForm, username: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input required placeholder="Mobile Phone" value={staffForm.phone} onChange={(e) => setStaffForm({ ...staffForm, phone: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Email (optional)" value={staffForm.email} onChange={(e) => setStaffForm({ ...staffForm, email: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Password (blank=auto)" value={staffForm.password} onChange={(e) => setStaffForm({ ...staffForm, password: e.target.value })} className="rounded-lg border px-3 py-2" />
              <button type="submit" className="sm:col-span-2 lg:col-span-5 py-2.5 rounded-xl bg-navy-900 text-white font-bold">
                + Add Staff Credential
              </button>
            </form>
            <div className="overflow-x-auto border rounded-xl">
              <table className="w-full text-xs">
                <thead className="bg-slate-100 text-slate-700">
                  <tr>
                    <th className="p-2.5 text-left">Staff Code</th>
                    <th className="p-2.5 text-left">Name</th>
                    <th className="p-2.5 text-left">Username</th>
                    <th className="p-2.5 text-left">Phone</th>
                    <th className="p-2.5 text-center">Status</th>
                    <th className="p-2.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {staffAccounts.map((stf) => (
                    <tr key={stf.id} className="border-t">
                      <td className="p-2.5 font-mono font-bold text-navy-900">{stf.staff_code}</td>
                      <td className="p-2.5 font-semibold">{stf.full_name}</td>
                      <td className="p-2.5 font-mono">{stf.username}</td>
                      <td className="p-2.5">{stf.phone}</td>
                      <td className="p-2.5 text-center">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${stf.is_active ? "bg-emerald-100 text-emerald-800" : "bg-red-100 text-red-700"}`}>
                          {stf.is_active ? "Active" : "Inactive"}
                        </span>
                      </td>
                      <td className="p-2.5 text-right space-x-1.5">
                        <button
                          type="button"
                          onClick={async () => {
                            if (!window.confirm(`Reset password for ${stf.full_name}?`)) return;
                            const r = await api.post(`/api/admin/staff/${stf.id}/reset-credentials`);
                            setCredentialsModal({ title: `Updated Staff Password — ${stf.full_name}`, type: "staff", data: r.data });
                          }}
                          className="px-2.5 py-1 rounded bg-indigo-50 text-indigo-700 font-semibold"
                        >
                          Reset Password
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            await api.delete(`/api/admin/staff/${stf.id}`);
                            loadAll();
                          }}
                          className="px-2.5 py-1 rounded border font-semibold"
                        >
                          {stf.is_active ? "Deactivate" : "Activate"}
                        </button>
                      </td>
                    </tr>
                  ))}
                  {staffAccounts.length === 0 && (
                    <tr><td colSpan={6} className="p-4 text-center text-slate-500">No staff accounts found.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* CONFIDENTIAL QUESTION PAPERS */}
      {tab === "papers" && (
        <div className="space-y-4">
          <div className="bg-amber-50 border border-amber-300 rounded-2xl p-4 text-xs text-amber-950 flex items-start gap-3">
            <ShieldCheck className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
            <div>
              <div className="font-bold text-sm">Administrator Question Paper Creator, Review, Staff &amp; Partner College Dispatch</div>
              <p className="mt-0.5">
                Create Question Papers directly below (manual, Gemini AI/Chat, or 1st/2nd Std visual diagrams), edit Answer Schemes, toggle Quiz Links, or dispatch any paper with a Secure PIN to <strong>Staff Portal</strong>, <strong>WhatsApp Group</strong>, or <strong>Partner Colleges</strong>.
              </p>
            </div>
          </div>

          <AdminQuestionPaperCreator
            classes={classes}
            subjects={subjects}
            exams={exams}
            notify={notify}
            onCreated={async () => {
              await loadAll();
            }}
          />

          {/* Partner Colleges / External Tuitions Directory */}
          <div className="bg-white rounded-2xl p-5 shadow-sm border space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-bold text-navy-900 text-base">Partner Colleges / External Tuitions Login Accounts</h3>
                <p className="text-xs text-slate-500">
                  Add external colleges or partner tuitions so they can log in under <strong>Partner College / Tuition</strong> and download dispatched Question Papers with a dedicated Secure PIN &amp; timestamp watermark.
                </p>
              </div>
              <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-blue-50 text-navy-900 border border-blue-200">
                {partnerAccounts.length} Registered
              </span>
            </div>

            <form
              onSubmit={async (e) => {
                e.preventDefault();
                try {
                  const res = await api.post("/api/admin/partners", partnerForm);
                  setPartnerCreds(res.data);
                  setPartnerForm({ college_name: "", username: "", phone: "", email: "", password: "" });
                  notify(res.data.message);
                  loadAll();
                } catch (err) {
                  notify(err.response?.data?.detail || "Could not create partner college account.", "error");
                }
              }}
              className="grid sm:grid-cols-2 lg:grid-cols-6 gap-2.5 text-xs"
            >
              <input
                required
                placeholder="College / Tuition Name"
                value={partnerForm.college_name}
                onChange={(e) => setPartnerForm({ ...partnerForm, college_name: e.target.value })}
                className="lg:col-span-2 rounded-lg border px-3 py-2"
              />
              <input
                required
                placeholder="Username (e.g. siddaganga1)"
                value={partnerForm.username}
                onChange={(e) => setPartnerForm({ ...partnerForm, username: e.target.value })}
                className="rounded-lg border px-3 py-2"
              />
              <input
                required
                placeholder="Mobile (+91...)"
                value={partnerForm.phone}
                onChange={(e) => setPartnerForm({ ...partnerForm, phone: e.target.value })}
                className="rounded-lg border px-3 py-2"
              />
              <input
                placeholder="Password (blank = Auto)"
                value={partnerForm.password}
                onChange={(e) => setPartnerForm({ ...partnerForm, password: e.target.value })}
                className="rounded-lg border px-3 py-2"
              />
              <button
                type="submit"
                className="px-4 py-2 rounded-lg bg-[#081B4B] hover:bg-blue-900 text-white font-bold"
              >
                + Add College Login
              </button>
            </form>

            {partnerCreds && (
              <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-300 text-xs flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="font-bold text-emerald-900">
                    Partner Login Created: {partnerCreds.college_name} ({partnerCreds.partner_code})
                  </div>
                  <div className="text-emerald-800 mt-0.5">
                    Username: <strong className="font-mono">{partnerCreds.username}</strong> • Password: <strong className="font-mono">{partnerCreds.partner_password}</strong> • Portal: <strong>/login/partner</strong>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    const txt = `AK TUITION PARTNER COLLEGE PORTAL LOGIN\nCollege: ${partnerCreds.college_name} (${partnerCreds.partner_code})\nUsername: ${partnerCreds.username}\nPassword: ${partnerCreds.partner_password}\nLogin: ${window.location.origin}/login/partner`;
                    navigator.clipboard?.writeText(txt);
                    notify("Partner College login credentials copied!");
                  }}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-700 text-white font-bold"
                >
                  <Copy className="w-3.5 h-3.5" /> Copy Login Details
                </button>
              </div>
            )}

            {partnerAccounts.length > 0 && (
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
                {partnerAccounts.map((pa) => (
                  <div key={pa.id} className="p-3 rounded-xl bg-slate-50 border flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-bold text-navy-900 truncate">{pa.college_name}</div>
                      <div className="text-[11px] text-slate-600 truncate">
                        <span className="font-mono font-semibold">{pa.partner_code}</span> • @{pa.username} • {pa.phone}
                      </div>
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      <button
                        type="button"
                        title="Reset Password"
                        onClick={async () => {
                          const r = await api.post(`/api/admin/partners/${pa.id}/reset-credentials`);
                          setPartnerCreds(r.data);
                          notify(`New password generated for ${pa.college_name}`);
                        }}
                        className="p-1.5 rounded border bg-white text-navy-900 hover:bg-blue-50"
                      >
                        <KeyRound className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        title="Delete Partner Account"
                        onClick={async () => {
                          if (!window.confirm(`Delete partner college account '${pa.college_name}'?`)) return;
                          await api.delete(`/api/admin/partners/${pa.id}?hard_delete=true`);
                          notify(`Deleted ${pa.college_name}`);
                          loadAll();
                        }}
                        className="p-1.5 rounded border bg-white text-red-600 hover:bg-red-50"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {partnerDispatchResult && (
            <div className="bg-blue-50 border border-blue-200 rounded-2xl p-4 text-xs flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="font-bold text-navy-900">{partnerDispatchResult.message}</div>
                <div className="text-slate-600 mt-0.5">
                  Sent Time: <strong>{partnerDispatchResult.dispatch?.sent_at_label}</strong> • Secure Partner PIN: <strong className="font-mono">{partnerDispatchResult.dispatch?.secure_pin}</strong>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {partnerDispatchResult.whatsapp_share_url && (
                  <a
                    href={partnerDispatchResult.whatsapp_share_url}
                    target="_blank"
                    rel="noreferrer"
                    className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white font-bold"
                  >
                    Share PIN on WhatsApp ↗
                  </a>
                )}
              </div>
            </div>
          )}

          {(qpDispatches.length > 0 || qpGroupResult) && (
            <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4 space-y-2.5 text-xs">
              <div className="font-bold text-emerald-900">
                Secure Question Paper PIN Dispatch (Tap Phone / Tap WhatsApp Group / Auto Sent)
              </div>
              {qpGroupResult && (
                <div className="bg-white p-2.5 rounded-lg border border-emerald-200 flex flex-wrap items-center justify-between gap-2">
                  <span>Group Broadcast Ready (<strong>AKQP-{qpGroupResult.id}</strong> • PIN: <strong className="font-mono">{qpGroupResult.staff_download_pin}</strong>)</span>
                  <div className="flex flex-wrap gap-2">
                    {qpGroupResult.whatsapp_group_share_url && (
                      <a
                        href={qpGroupResult.whatsapp_group_share_url}
                        target="_blank"
                        rel="noreferrer"
                        className="px-3 py-1 rounded bg-emerald-700 text-white font-bold"
                      >
                        Tap Share to WhatsApp Group
                      </a>
                    )}
                    <button
                      type="button"
                      onClick={() => {
                        navigator.clipboard?.writeText(qpGroupResult.group_message_text || "");
                        notify("Question paper message + PIN copied for Group!");
                      }}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded border text-slate-800 font-bold"
                    >
                      <Copy className="w-3 h-3" /> Copy for Group
                    </button>
                  </div>
                </div>
              )}
              {qpDispatches.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {qpDispatches.map((d, idx) => (
                    <div key={idx} className="bg-white p-2 rounded border flex flex-wrap items-center gap-2">
                      <span><strong>{d.staff_name}</strong> ({d.phone})</span>
                      {d.whatsapp_url && <a href={d.whatsapp_url} target="_blank" rel="noreferrer" className="px-2.5 py-1 rounded bg-emerald-600 text-white font-bold">Send PIN WhatsApp</a>}
                      {d.sms_url && <a href={d.sms_url} className="px-2.5 py-1 rounded bg-navy-900 text-white font-bold">Send PIN SMS</a>}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 bg-gradient-to-r from-teal-900 to-[#081B4B] text-white rounded-2xl p-4 shadow-sm">
            <div className="text-xs">
              <div className="font-extrabold text-sm">Broadcast All Affiliated Colleges &amp; 2-Hour Confidentiality Auto-Disappear</div>
              <p className="text-teal-100 mt-0.5">
                Sending any confidential Question Paper &amp; Answer Sheet automatically sets a 2-hour download window in Staff &amp; Partner portals.
              </p>
            </div>
            <button
              type="button"
              onClick={async () => {
                if (!window.confirm("Send ALL current Question Papers & Answer Sheets to ALL active Affiliated Colleges & Staff at once? (Each expires cleanly after 2 hours.)")) return;
                try {
                  const res = await api.post("/api/admin/question-papers/send-all-colleges-batch");
                  notify(res.data.message);
                  loadAll();
                } catch (err) {
                  notify(err.response?.data?.detail || "Batch dispatch failed.", "error");
                }
              }}
              className="px-4 py-2.5 rounded-xl bg-[#C9A227] hover:bg-amber-400 text-[#081B4B] text-xs font-extrabold shrink-0 shadow"
            >
              Send ALL QPs to ALL Affiliated Colleges at Once
            </button>
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            {adminPapers.map((p) => (
              <div key={p.id} className="bg-white rounded-2xl p-5 shadow-sm border flex flex-col justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <span className="text-[11px] font-mono font-bold px-2 py-0.5 rounded bg-blue-50 text-navy-900">AKQP-{p.id}</span>
                      <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase ${p.admin_approved ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
                        {p.admin_approved ? "QPDS Approved" : "Queued in QPDS"}
                      </span>
                      {p.qpds_unlock_at_label && (
                        <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase ${p.qpds_is_sealed ? "bg-red-100 text-red-800" : "bg-blue-100 text-navy-900"}`}>
                          {p.qpds_is_sealed ? `SEALED UNTIL ${p.qpds_unlock_at_label}` : `UNLOCKED ${p.qpds_unlock_at_label}`}
                        </span>
                      )}
                      {p.qpds_expires_at_label && (
                        <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase ${p.qpds_is_expired ? "bg-red-100 text-red-700 border border-red-300" : "bg-teal-50 text-teal-800 border border-teal-200"}`}>
                          {p.qpds_is_expired ? "EXPIRED (AUTO-HIDDEN)" : `AUTO-HIDES: ${p.qpds_expires_at_label}`}
                        </span>
                      )}
                      {p.has_uploaded_pdf && (
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-100 text-amber-900 border border-amber-300">
                          {p.source_mode === "IMAGE_UPLOAD" ? "Uploaded Image" : "Uploaded PDF"}{p.uploaded_pdf_name ? `: ${p.uploaded_pdf_name}` : ""}
                        </span>
                      )}
                      {p.source_mode === "TEXT_IMPORT" && (
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-indigo-100 text-indigo-800 border border-indigo-200">
                          Text → AK Template
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="inline-flex items-center gap-1 text-[11px] text-emerald-700 font-semibold">
                        <Clock className="w-3.5 h-3.5" /> Submitted: {p.submitted_at_label}
                      </span>
                      <button
                        type="button"
                        onClick={async () => {
                          if (!window.confirm(`Permanently delete Question Paper AKQP-${p.id} (${p.title})?`)) return;
                          await api.delete(`/api/admin/question-papers/${p.id}`);
                          notify(`Question paper AKQP-${p.id} deleted.`);
                          loadAll();
                        }}
                        className="p-1 rounded bg-red-50 text-red-600 hover:bg-red-100"
                        title="Delete Question Paper"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                  <h4 className="font-bold text-navy-900 text-base mt-2">{p.title}</h4>
                  <div className="text-xs text-slate-600 mt-1 space-y-0.5">
                    <div>Exam: <strong>{p.exam_name}</strong></div>
                    <div>{p.class_name} • {p.subject_name} ({p.subject_code}) • {p.question_count} Qs • {p.total_marks} Marks ({p.duration_minutes} mins)</div>
                    <div>Submitted by: <strong>{p.teacher_name}</strong></div>
                    {p.admin_approved && p.staff_download_pin && (
                      <div className="mt-1.5 p-2 rounded-lg bg-indigo-50 border border-indigo-200 flex flex-wrap items-center justify-between gap-2 text-indigo-950">
                        <span>Secure Staff PIN: <strong className="font-mono text-sm tracking-widest text-indigo-800">{p.staff_download_pin}</strong></span>
                        <button
                          type="button"
                          onClick={() => {
                            navigator.clipboard?.writeText(p.staff_download_pin);
                            notify(`Staff PIN ${p.staff_download_pin} copied.`);
                          }}
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-indigo-700 text-white text-[10px] font-bold"
                        >
                          <Copy className="w-3 h-3" /> Copy PIN
                        </button>
                      </div>
                    )}
                    {p.staff_downloaded_at_label && (
                      <div className="text-[11px] text-emerald-700 font-semibold mt-1">
                        Staff Downloaded: {p.staff_downloaded_at_label} by {p.staff_downloaded_by} ({p.staff_download_count}x)
                      </div>
                    )}
                  </div>
                </div>
                <div className="space-y-2">
                  <input
                    placeholder="Optional Custom Phone / Staff Mobile to Send PIN (+91...)"
                    value={qpPhoneMap[p.id] || ""}
                    onChange={(e) => setQpPhoneMap({ ...qpPhoneMap, [p.id]: e.target.value })}
                    className="w-full rounded-lg border px-3 py-1.5 text-xs"
                  />
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        if (p.has_uploaded_pdf && (!p.questions || p.questions.length === 0)) {
                          openAuthorizedPdf(`/api/admin/question-papers/${p.id}/pdf`, p.uploaded_pdf_name || `AK_UPLOADED_QP_${p.id}.pdf`);
                        } else {
                          setPreviewQp(p);
                        }
                      }}
                      className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-navy-900 hover:bg-royal-700 text-white text-xs font-bold"
                    >
                      <Eye className="w-4 h-4" /> {p.has_uploaded_pdf && (!p.questions || p.questions.length === 0) ? "Preview Uploaded PDF" : "Preview Standard Text"}
                    </button>
                    <button
                      type="button"
                      onClick={() => openAuthorizedPdf(`/api/admin/question-papers/${p.id}/pdf`, `AK_ADMIN_CONFIDENTIAL_QP_${p.id}.pdf`)}
                      className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-red-800 hover:bg-red-900 text-white text-xs font-bold"
                    >
                      <Download className="w-4 h-4" /> Open / Save QP PDF
                    </button>
                    <button
                      type="button"
                      onClick={() => openAuthorizedPdf(`/api/admin/question-papers/${p.id}/scheme-pdf`, `AK_Answer_Scheme_AKQP_${p.id}.pdf`)}
                      className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-bold"
                    >
                      <Download className="w-4 h-4" /> Scheme PDF
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        try {
                          const res = await api.post(`/api/admin/question-papers/${p.id}/generate-scheme`);
                          notify(res.data.message);
                          await loadAll();
                          await openAuthorizedPdf(`/api/admin/question-papers/${p.id}/scheme-pdf`, `AK_Answer_Scheme_AKQP_${p.id}.pdf`);
                        } catch (err) {
                          notify(err.parsedMessage || err.response?.data?.detail || "Could not generate scheme.", "error");
                        }
                      }}
                      className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-teal-700 hover:bg-teal-800 text-white text-xs font-bold"
                    >
                      Gemini Scheme
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setAdminSchemeModal({
                          id: p.id,
                          title: p.title,
                          evaluation_scheme: p.evaluation_scheme || "",
                          questions: (p.questions || []).map((q) => ({ ...q })),
                        })
                      }
                      className="sm:col-span-2 inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-xl border border-amber-600 text-amber-800 hover:bg-amber-50 text-xs font-bold"
                    >
                      Edit Manual Answer Scheme
                    </button>
                    {p.share_code && (
                      <div className="sm:col-span-2 flex flex-wrap gap-1.5 bg-slate-50 p-2 rounded-xl border">
                        <button
                          type="button"
                          onClick={async () => {
                            const res = await api.post(`/api/admin/question-papers/${p.id}/toggle-quiz-link`);
                            notify(res.data.message);
                            loadAll();
                          }}
                          className={`px-2.5 py-1 rounded-lg text-[11px] font-bold ${
                            p.quiz_link_enabled ? "bg-emerald-600 text-white" : "bg-white border text-slate-700"
                          }`}
                        >
                          {p.quiz_link_enabled ? `Quiz LIVE (${p.share_code})` : `Enable Quiz (${p.share_code})`}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            const url = `${window.location.origin}/quiz/${p.share_code}`;
                            navigator.clipboard?.writeText(url);
                            notify(`Copied Student Quiz Link: ${url}`);
                          }}
                          className="px-2.5 py-1 rounded-lg bg-blue-50 text-navy-900 border border-blue-200 text-[11px] font-bold"
                        >
                          Copy Quiz Link
                        </button>
                        <a
                          href={`/quiz/${p.share_code}`}
                          target="_blank"
                          rel="noreferrer"
                          className="px-2.5 py-1 rounded-lg bg-white border text-slate-700 text-[11px] font-bold"
                        >
                          Open ↗
                        </a>
                      </div>
                    )}
                    <button
                      type="button"
                      onClick={async () => {
                        const res = await api.post(`/api/admin/question-papers/${p.id}/approve`, {
                          regenerate_pin: false,
                          send_notifications: true,
                          staff_phone: (qpPhoneMap[p.id] || "").trim() || null,
                        });
                        notify(res.data.message);
                        setQpDispatches(res.data.dispatches || []);
                        setQpGroupResult(res.data);
                        loadAll();
                      }}
                      className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold"
                    >
                      <Send className="w-3.5 h-3.5" /> {p.admin_approved ? "Send PIN to Phone / Staff" : "Approve & Send PIN"}
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        const res = await api.post(`/api/admin/question-papers/${p.id}/send-group`);
                        notify(res.data.message);
                        setQpGroupResult(res.data);
                        loadAll();
                      }}
                      className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-indigo-700 hover:bg-indigo-800 text-white text-xs font-bold"
                    >
                      <Send className="w-3.5 h-3.5" /> Send to Group (Tap / Auto)
                    </button>
                    {p.admin_approved && (
                      <button
                        type="button"
                        onClick={async () => {
                          if (!window.confirm(`Generate a NEW PIN for AKQP-${p.id}? The previous PIN (${p.staff_download_pin}) will stop working.`)) return;
                          const res = await api.post(`/api/admin/question-papers/${p.id}/approve`, {
                            regenerate_pin: true,
                            send_notifications: true,
                            staff_phone: (qpPhoneMap[p.id] || "").trim() || null,
                          });
                          notify(res.data.message);
                          setQpDispatches(res.data.dispatches || []);
                          setQpGroupResult(res.data);
                          loadAll();
                        }}
                        className="sm:col-span-2 inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-xl border border-indigo-600 text-indigo-700 hover:bg-indigo-50 text-xs font-bold"
                      >
                        <KeyRound className="w-3.5 h-3.5" /> Generate New PIN
                      </button>
                    )}
                  </div>

                  {/* Automatic QPDS Vault & Batch Dispatch */}
                  <div className="pt-2.5 mt-2 border-t border-indigo-200 bg-indigo-50/60 p-3 rounded-xl space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-bold text-indigo-950">
                      <span>QPDS Automatic Delivery System (Staff + All Colleges + Group)</span>
                      {p.qpds_sent_at_label && <span className="text-indigo-700">Queued: {p.qpds_sent_at_label}</span>}
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        type="datetime-local"
                        value={qpdsScheduleMap[p.id] || ""}
                        onChange={(e) => setQpdsScheduleMap({ ...qpdsScheduleMap, [p.id]: e.target.value })}
                        className="rounded-lg border px-2.5 py-1.5 text-xs bg-white"
                        title="Optional QPDS Auto-Unlock Time (leave blank for immediate unlock)"
                      />
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            const rawTime = qpdsScheduleMap[p.id] || "";
                            const res = await api.post(`/api/admin/question-papers/${p.id}/qpds-dispatch`, {
                              unlock_at: rawTime ? new Date(rawTime).toISOString() : null,
                              clear_schedule: !rawTime,
                              send_to_staff: true,
                              send_to_all_partners: true,
                              send_to_group: true,
                            });
                            notify(res.data.message);
                            setQpGroupResult({
                              id: p.id,
                              staff_download_pin: res.data.staff_download_pin,
                              whatsapp_group_share_url: res.data.whatsapp_group_share_url,
                              group_message_text: res.data.message,
                            });
                            loadAll();
                          } catch (err) {
                            notify(err.response?.data?.detail || "QPDS Auto-Dispatch failed.", "error");
                          }
                        }}
                        className="flex-1 min-w-[180px] px-3 py-1.5 rounded-lg bg-[#081B4B] hover:bg-blue-900 text-white text-xs font-bold"
                      >
                        Auto-Run QPDS (Deliver Now / Scheduled)
                      </button>
                      {p.qpds_is_sealed && (
                        <button
                          type="button"
                          onClick={async () => {
                            const res = await api.post(`/api/admin/question-papers/${p.id}/qpds-dispatch`, {
                              clear_schedule: true,
                              send_to_staff: false,
                              send_to_all_partners: false,
                              send_to_group: false,
                            });
                            notify(res.data.message);
                            loadAll();
                          }}
                          className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-bold"
                        >
                          Unlock Now
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Separate Download & Secure PIN for Another College / External Tuition */}
                  <div className="pt-2.5 mt-2 border-t border-slate-200 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[11px] font-bold text-navy-900">
                        Send to Affiliated Colleges / External Tuitions (Auto-Disappears in 2 Hrs)
                      </span>
                      <button
                        type="button"
                        disabled={partnerAccounts.length === 0}
                        onClick={async () => {
                          try {
                            const res = await api.post(`/api/admin/question-papers/${p.id}/send-all-colleges`);
                            notify(res.data.message);
                            setQpGroupResult({
                              id: p.id,
                              staff_download_pin: res.data.staff_download_pin,
                              whatsapp_group_share_url: res.data.whatsapp_group_share_url,
                              group_message_text: res.data.message,
                            });
                            loadAll();
                          } catch (err) {
                            notify(err.response?.data?.detail || "Send to all affiliated colleges failed.", "error");
                          }
                        }}
                        className="px-3 py-1.5 rounded-lg bg-gradient-to-r from-teal-700 to-[#081B4B] hover:opacity-95 text-white text-[11px] font-extrabold disabled:opacity-50"
                      >
                        {p.qpds_is_expired ? "Re-Send to ALL Colleges (Fresh 2 Hrs)" : "Send QP to ALL Affiliated Colleges at Once"}
                      </button>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <select
                        value={partnerTargetMap[p.id] || (partnerAccounts[0] ? String(partnerAccounts[0].id) : "")}
                        onChange={(e) => setPartnerTargetMap({ ...partnerTargetMap, [p.id]: e.target.value })}
                        className="flex-1 min-w-[160px] rounded-lg border px-2.5 py-1.5 text-xs bg-white"
                      >
                        {partnerAccounts.length === 0 ? (
                          <option value="">Add a Partner College above first</option>
                        ) : (
                          partnerAccounts.map((pa) => (
                            <option key={pa.id} value={pa.id}>
                              {pa.college_name} ({pa.partner_code})
                            </option>
                          ))
                        )}
                      </select>
                      <button
                        type="button"
                        disabled={partnerAccounts.length === 0}
                        onClick={async () => {
                          const targetId = Number(partnerTargetMap[p.id] || partnerAccounts[0]?.id);
                          if (!targetId) return;
                          try {
                            const res = await api.post(`/api/admin/question-papers/${p.id}/dispatch-partner`, {
                              partner_user_id: targetId,
                              send_notifications: true,
                            });
                            notify(res.data.message);
                            setPartnerDispatchResult(res.data);
                            loadAll();
                          } catch (err) {
                            notify(err.response?.data?.detail || "Could not dispatch to partner college.", "error");
                          }
                        }}
                        className="px-3 py-1.5 rounded-lg bg-teal-700 hover:bg-teal-800 text-white text-xs font-bold disabled:opacity-50"
                      >
                        Send to College &amp; Create PIN
                      </button>
                    </div>
                    {(p.partner_dispatches || []).length > 0 && (
                      <div className="space-y-1.5">
                        {p.partner_dispatches.map((pd) => (
                          <div key={pd.id} className="p-2 rounded-lg bg-teal-50 border border-teal-200 text-[11px] flex flex-wrap items-center justify-between gap-2">
                            <div>
                              <span className="font-bold text-teal-950">{pd.college_name}</span> • PIN: <strong className="font-mono text-teal-800">{pd.secure_pin}</strong>
                              <div className="text-[10px] text-teal-800">
                                Sent: {pd.sent_at_label} | {pd.downloaded_at_label ? `Downloaded: ${pd.downloaded_at_label} (${pd.download_count}x)` : "Not yet downloaded"}
                              </div>
                            </div>
                            <button
                              type="button"
                              onClick={() => {
                                navigator.clipboard?.writeText(pd.secure_pin);
                                notify(`Copied Partner PIN ${pd.secure_pin} for ${pd.college_name}`);
                              }}
                              className="px-2 py-1 rounded bg-teal-700 text-white text-[10px] font-bold"
                            >
                              Copy PIN
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ))}
            {adminPapers.length === 0 && (
              <div className="sm:col-span-2 bg-white rounded-2xl p-8 text-center text-slate-500 border">No question papers submitted by teachers yet.</div>
            )}
          </div>

          <QuestionPaperPreviewModal
            paper={previewQp}
            onClose={() => setPreviewQp(null)}
            onCopied={(msg) => notify(msg)}
            onDownloadPdf={() => openAuthorizedPdf(`/api/admin/question-papers/${previewQp.id}/pdf`, `AK_ADMIN_CONFIDENTIAL_QP_${previewQp.id}.pdf`)}
          />
        </div>
      )}

      {/* CLASSES & SUBJECTS */}
      {tab === "classes" && (
        <div className="space-y-6">
          <div className="grid lg:grid-cols-2 gap-6">
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                try {
                  await api.post("/api/admin/classes", {
                    ...classForm,
                    grade_level: Number(classForm.grade_level),
                    capacity: Number(classForm.capacity),
                    tuition_fee: Number(classForm.tuition_fee),
                  });
                  notify("Class section created.");
                  loadAll();
                } catch (err) {
                  notify(err.response?.data?.detail || "Error creating class.", "error");
                }
              }}
              className="bg-white rounded-2xl p-5 shadow-sm border space-y-3"
            >
              <h3 className="font-bold text-navy-900">Create Class / Section (1–10)</h3>
              <div className="grid grid-cols-3 gap-3">
                <input type="number" min={1} max={10} required placeholder="Grade (1-10)" value={classForm.grade_level} onChange={(e) => setClassForm({ ...classForm, grade_level: e.target.value, name: `Class ${e.target.value}` })} className="rounded-lg border px-3 py-2 text-sm" />
                <input required placeholder="Class Name" value={classForm.name} onChange={(e) => setClassForm({ ...classForm, name: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
                <input required placeholder="Section (A, B...)" value={classForm.section} onChange={(e) => setClassForm({ ...classForm, section: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
              </div>
              <button type="submit" className="px-4 py-2 rounded-xl bg-navy-900 text-white text-sm font-semibold">Add Class Section</button>
            </form>

            <form
              onSubmit={async (e) => {
                e.preventDefault();
                try {
                  await api.post("/api/admin/subjects", subjectForm);
                  notify("Subject added.");
                  setSubjectForm({ name: "", code: "", description: "" });
                  loadAll();
                } catch (err) {
                  notify(err.response?.data?.detail || "Error adding subject.", "error");
                }
              }}
              className="bg-white rounded-2xl p-5 shadow-sm border space-y-3"
            >
              <h3 className="font-bold text-navy-900">Add Subject</h3>
              <div className="grid grid-cols-2 gap-3">
                <input required placeholder="Subject Name" value={subjectForm.name} onChange={(e) => setSubjectForm({ ...subjectForm, name: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
                <input required placeholder="Code (e.g. PHY)" value={subjectForm.code} onChange={(e) => setSubjectForm({ ...subjectForm, code: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
              </div>
              <input placeholder="Description" value={subjectForm.description} onChange={(e) => setSubjectForm({ ...subjectForm, description: e.target.value })} className="w-full rounded-lg border px-3 py-2 text-sm" />
              <button type="submit" className="px-4 py-2 rounded-xl bg-royal-600 text-white text-sm font-semibold">Add Subject</button>
            </form>
          </div>

          <div className="bg-white rounded-2xl p-5 shadow-sm border space-y-3">
            <h3 className="font-bold text-navy-900">Assign Subjects to Class</h3>
            <div className="flex flex-wrap gap-3 items-center">
              <select
                value={classSubjForm.class_id}
                onChange={(e) => {
                  const cid = e.target.value;
                  const cls = classes.find((c) => String(c.id) === String(cid));
                  setClassSubjForm({ class_id: cid, subject_ids: cls ? cls.subjects.map((s) => s.id) : [] });
                }}
                className="rounded-lg border px-3 py-2 text-sm"
              >
                <option value="">Select Class</option>
                {classes.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.section})</option>)}
              </select>
              <div className="flex flex-wrap gap-2">
                {subjects.map((s) => {
                  const checked = classSubjForm.subject_ids.includes(s.id);
                  return (
                    <label key={s.id} className={`px-3 py-1.5 rounded-lg border text-xs font-semibold cursor-pointer ${checked ? "bg-navy-900 text-white" : "bg-slate-50"}`}>
                      <input
                        type="checkbox"
                        className="hidden"
                        checked={checked}
                        onChange={() => {
                          const next = checked
                            ? classSubjForm.subject_ids.filter((id) => id !== s.id)
                            : [...classSubjForm.subject_ids, s.id];
                          setClassSubjForm({ ...classSubjForm, subject_ids: next });
                        }}
                      />
                      {s.name}
                    </label>
                  );
                })}
              </div>
              <button
                onClick={async () => {
                  if (!classSubjForm.class_id) return;
                  await api.post("/api/admin/class-subjects", { class_id: Number(classSubjForm.class_id), subject_ids: classSubjForm.subject_ids });
                  notify("Class subjects updated.");
                  loadAll();
                }}
                className="px-4 py-2 rounded-lg bg-gold-500 text-navy-950 font-bold text-xs"
              >
                Save Mapping
              </button>
            </div>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {classes.map((c) => (
              <div key={c.id} className="bg-white rounded-2xl p-4 shadow-sm border">
                <div className="flex justify-between items-center">
                  <div className="font-bold text-navy-900">{c.name} — Section {c.section}</div>
                  <span className="px-2.5 py-0.5 rounded-full bg-blue-50 text-royal-700 text-xs font-bold">
                    Strength: {c.student_strength} / {c.capacity}
                  </span>
                </div>
                <div className="flex flex-wrap gap-1 mt-3">
                  {c.subjects.map((s) => (
                    <span key={s.id} className="px-2 py-0.5 rounded bg-slate-100 text-xs text-slate-700">{s.code}</span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* FEE APPROVALS & OFFICIAL RECEIPTS */}
      {tab === "fees" && (
        <div className="space-y-6">
          <div className="bg-amber-50 border border-gold-400 rounded-2xl p-4 text-sm text-navy-900">
            <strong>Teacher Fee Verification Workflow:</strong> Fees collected by teachers appear below as <strong>PENDING</strong>. Click <strong>Verify &amp; Approve</strong> to credit the student balance, generate the signed <strong>Official Fee Receipt PDF</strong>, and prepare/send the SMS &amp; WhatsApp receipt link to the parent.
          </div>

          {feeDispatches.length > 0 && (
            <div className="bg-emerald-50 border border-emerald-300 rounded-2xl p-4 space-y-2">
              <div className="flex items-center justify-between">
                <div className="font-bold text-emerald-900 text-sm">Verified Fee Receipt SMS &amp; WhatsApp Ready</div>
                <button onClick={() => setFeeDispatches([])} className="text-xs text-slate-500 hover:underline">Dismiss</button>
              </div>
              {feeDispatches.map((d, i) => (
                <div key={i} className="p-2.5 rounded-lg bg-white border flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div>
                    <strong className="uppercase">{d.target}</strong>: <span className="font-mono font-bold">{d.phone}</span>
                    <span className={`ml-2 px-2 py-0.5 rounded font-bold ${d.status === "SENT" ? "bg-emerald-100 text-emerald-800" : "bg-blue-50 text-royal-700"}`}>
                      {d.status === "SENT" ? "AUTO SENT" : "READY TO SEND"}
                    </span>
                  </div>
                  <div className="flex gap-2">
                    {d.sms_url && (
                      <a href={d.sms_url} className="px-3 py-1 rounded-lg bg-navy-900 text-white font-bold">
                        Send SMS with PDF Link
                      </a>
                    )}
                    {d.whatsapp_url && (
                      <a href={d.whatsapp_url} target="_blank" rel="noreferrer" className="px-3 py-1 rounded-lg bg-emerald-600 text-white font-bold">
                        Send WhatsApp PDF
                      </a>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="bg-white rounded-2xl shadow-sm border overflow-x-auto">
            <div className="p-4 border-b font-bold text-navy-900 flex items-center justify-between">
              <span>Pending Teacher Fee Collections ({pendingFeeCount})</span>
            </div>
            {(feeData.pending_collections || []).length === 0 ? (
              <div className="p-6 text-sm text-slate-500 text-center">No pending teacher fee collections awaiting verification.</div>
            ) : (
              <table className="w-full text-xs">
                <thead className="bg-navy-900 text-white uppercase">
                  <tr>
                    <th className="p-3 text-left">Date</th>
                    <th className="p-3 text-left">Student</th>
                    <th className="p-3 text-left">Collected By</th>
                    <th className="p-3 text-center">Amount</th>
                    <th className="p-3 text-center">Mode</th>
                    <th className="p-3 text-right">Verify / Reject</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {feeData.pending_collections.map((p) => (
                    <tr key={p.id}>
                      <td className="p-3">{p.payment_date}</td>
                      <td className="p-3 font-semibold">{p.student_code} - {p.student_name} ({p.class_name})</td>
                      <td className="p-3">{p.recorded_by}</td>
                      <td className="p-3 text-center font-bold text-navy-900">Rs. {p.amount.toLocaleString()}</td>
                      <td className="p-3 text-center">{p.payment_mode} {p.reference_number ? `(${p.reference_number})` : ""}</td>
                      <td className="p-3 text-right space-x-2 whitespace-nowrap">
                        <button
                          onClick={async () => {
                            try {
                              const res = await api.post(`/api/admin/fee-collections/${p.id}/review`, { action: "APPROVE", send_notifications: true });
                              setFeeDispatches(res.data.dispatches || []);
                              notify(res.data.message);
                              loadAll();
                            } catch (err) {
                              notify(err.response?.data?.detail || "Verification failed.", "error");
                            }
                          }}
                          className="px-3 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white font-bold"
                        >
                          Verify &amp; Approve (PDF + SMS)
                        </button>
                        <button
                          onClick={async () => {
                            try {
                              await api.post(`/api/admin/fee-collections/${p.id}/review`, { action: "REJECT", rejection_reason: "Rejected by Admin" });
                              notify("Fee collection rejected.");
                              loadAll();
                            } catch (err) {
                              notify(err.response?.data?.detail || "Rejection failed.", "error");
                            }
                          }}
                          className="px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white font-bold"
                        >
                          Reject
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          <div className="bg-white rounded-2xl shadow-sm border overflow-x-auto">
            <div className="p-4 border-b font-bold text-navy-900">Verified Payments &amp; Official Fee Receipt PDFs</div>
            <table className="w-full text-xs">
              <thead className="bg-slate-100 uppercase">
                <tr>
                  <th className="p-3 text-left">Receipt No</th>
                  <th className="p-3 text-left">Date</th>
                  <th className="p-3 text-left">Student</th>
                  <th className="p-3 text-center">Amount</th>
                  <th className="p-3 text-center">Mode</th>
                  <th className="p-3 text-right">Download PDF / Send SMS</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {(feeData.payments || []).map((p) => (
                  <tr key={p.id}>
                    <td className="p-3 font-mono font-bold text-royal-700">{p.receipt_number || `AKR-${p.id}`}</td>
                    <td className="p-3">{p.payment_date}</td>
                    <td className="p-3 font-semibold">{p.student_code} - {p.student_name}</td>
                    <td className="p-3 text-center font-bold">Rs. {p.amount.toLocaleString()}</td>
                    <td className="p-3 text-center">{p.payment_mode}</td>
                    <td className="p-3 text-right space-x-2 whitespace-nowrap">
                      <button
                        onClick={() => openAuthorizedPdf(`/api/admin/payments/${p.id}/receipt-pdf`, `AK_Receipt_${p.student_code}_${p.id}.pdf`)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-navy-900 text-white font-bold"
                      >
                        <Download className="w-3.5 h-3.5" /> Receipt PDF
                      </button>
                      {p.sms_url && (
                        <a href={p.sms_url} className="inline-flex items-center px-2.5 py-1 rounded-lg bg-royal-600 text-white font-bold">
                          SMS PDF Link
                        </a>
                      )}
                      {p.whatsapp_url && (
                        <a href={p.whatsapp_url} target="_blank" rel="noreferrer" className="inline-flex items-center px-2.5 py-1 rounded-lg bg-emerald-600 text-white font-bold">
                          WhatsApp PDF
                        </a>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* FACULTY SALARIES & BANK PAYOUTS */}
      {tab === "salaries" && (
        <div className="space-y-6">
          {lastSalaryResult && (
            <div className="bg-emerald-50 border border-emerald-300 rounded-lg p-4 space-y-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-bold text-emerald-900 text-sm">
                  {lastSalaryResult.message}
                </div>
                <button onClick={() => setLastSalaryResult(null)} className="text-slate-500 hover:underline">Dismiss</button>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => openAuthorizedPdf(`/api/admin/salaries/${lastSalaryResult.id}/slip-pdf`, `AK_SalarySlip_${lastSalaryResult.id}.pdf`)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-navy-900 text-white font-bold"
                >
                  <Download className="w-3.5 h-3.5" /> Open Salary Slip PDF
                </button>
                {lastSalaryResult.upi_pay_url && (
                  <a href={lastSalaryResult.upi_pay_url} className="inline-flex items-center px-3 py-1.5 rounded bg-amber-600 text-white font-bold">
                    Open UPI App to Transfer
                  </a>
                )}
                {lastSalaryResult.dispatches?.[0]?.sms_url && (
                  <a href={lastSalaryResult.dispatches[0].sms_url} className="inline-flex items-center px-3 py-1.5 rounded bg-royal-600 text-white font-bold">
                    Send Slip via SMS
                  </a>
                )}
                {lastSalaryResult.dispatches?.[0]?.whatsapp_url && (
                  <a href={lastSalaryResult.dispatches[0].whatsapp_url} target="_blank" rel="noreferrer" className="inline-flex items-center px-3 py-1.5 rounded bg-emerald-700 text-white font-bold">
                    Send Slip via WhatsApp
                  </a>
                )}
              </div>
            </div>
          )}

          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                const res = await api.post("/api/admin/salaries/pay", {
                  ...salaryForm,
                  teacher_id: Number(salaryForm.teacher_id),
                  payout_id: salaryForm.payout_id ? Number(salaryForm.payout_id) : null,
                  base_salary: Number(salaryForm.base_salary) || 0,
                  bonus: Number(salaryForm.bonus) || 0,
                  deductions: Number(salaryForm.deductions) || 0,
                });
                setLastSalaryResult(res.data);
                notify(res.data.message);
                setSalaryForm({
                  teacher_id: "",
                  payout_id: null,
                  month_label: new Date().toLocaleDateString("en-US", { month: "long", year: "numeric" }),
                  base_salary: "",
                  bonus: "0",
                  deductions: "0",
                  payment_mode: "BANK_TRANSFER",
                  transaction_reference: "",
                  remarks: "",
                });
                loadAll();
              } catch (err) {
                notify(err.response?.data?.detail || "Salary payout failed.", "error");
              }
            }}
            className="bg-white rounded-lg p-5 shadow-sm border border-slate-300 space-y-4"
          >
            <div>
              <h3 className="font-bold text-navy-900 text-base">Send Teacher Salary Through Portal</h3>
              <p className="text-xs text-slate-600">
                Select a teacher (or click Pay Salary on any row below) to verify their bank details, issue the Official Salary Slip PDF, and send confirmation via SMS/WhatsApp.
              </p>
            </div>
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-sm">
              <select
                required
                value={salaryForm.teacher_id}
                onChange={(e) => setSalaryForm({ ...salaryForm, teacher_id: e.target.value, payout_id: null })}
                className="sm:col-span-2 rounded border border-slate-300 px-3 py-2 bg-white font-semibold"
              >
                <option value="">Select Faculty Member *</option>
                {(salaryData.teachers || []).map((t) => (
                  <option key={t.teacher_id} value={t.teacher_id}>
                    {t.teacher_code} - {t.teacher_name} ({t.has_bank_details ? `${t.bank_name || "UPI"}: ${t.bank_account_number || t.upi_id}` : "Bank Not Submitted Yet"})
                  </option>
                ))}
              </select>
              <input
                required
                placeholder="Salary Month (e.g. November 2026)"
                value={salaryForm.month_label}
                onChange={(e) => setSalaryForm({ ...salaryForm, month_label: e.target.value })}
                className="rounded border border-slate-300 px-3 py-2"
              />
              <select
                value={salaryForm.payment_mode}
                onChange={(e) => setSalaryForm({ ...salaryForm, payment_mode: e.target.value })}
                className="rounded border border-slate-300 px-3 py-2 bg-white"
              >
                <option value="BANK_TRANSFER">Bank Transfer</option>
                <option value="NEFT">NEFT</option>
                <option value="IMPS">IMPS</option>
                <option value="UPI">UPI</option>
                <option value="CASH">Cash</option>
              </select>
              <input
                type="number"
                required
                min={0}
                placeholder="Base Salary (Rs.) *"
                value={salaryForm.base_salary}
                onChange={(e) => setSalaryForm({ ...salaryForm, base_salary: e.target.value })}
                className="rounded border border-slate-300 px-3 py-2 font-semibold"
              />
              <input
                type="number"
                min={0}
                placeholder="Bonus (Rs.)"
                value={salaryForm.bonus}
                onChange={(e) => setSalaryForm({ ...salaryForm, bonus: e.target.value })}
                className="rounded border border-slate-300 px-3 py-2"
              />
              <input
                type="number"
                min={0}
                placeholder="Deductions (Rs.)"
                value={salaryForm.deductions}
                onChange={(e) => setSalaryForm({ ...salaryForm, deductions: e.target.value })}
                className="rounded border border-slate-300 px-3 py-2"
              />
              <input
                placeholder="UTR / Transaction Ref"
                value={salaryForm.transaction_reference}
                onChange={(e) => setSalaryForm({ ...salaryForm, transaction_reference: e.target.value })}
                className="rounded border border-slate-300 px-3 py-2 font-mono"
              />
            </div>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="text-sm font-bold text-navy-900">
                Net Payout: Rs.{" "}
                {Math.max(
                  0,
                  Number(salaryForm.base_salary || 0) + Number(salaryForm.bonus || 0) - Number(salaryForm.deductions || 0)
                ).toLocaleString()}
              </div>
              <button type="submit" className="px-6 py-2 rounded bg-navy-900 hover:bg-royal-600 text-white text-sm font-bold">
                Send Salary &amp; Issue Slip PDF
              </button>
            </div>
          </form>

          <div className="bg-white rounded-lg shadow-sm border border-slate-300 overflow-x-auto">
            <div className="p-4 border-b font-bold text-navy-900 text-sm">Faculty Bank Details Directory &amp; Pending Salary Requests</div>
            <table className="w-full text-xs">
              <thead className="bg-navy-900 text-white uppercase">
                <tr>
                  <th className="p-3 text-left">Teacher</th>
                  <th className="p-3 text-left">Bank / Holder</th>
                  <th className="p-3 text-left">Account / IFSC / UPI</th>
                  <th className="p-3 text-center">Pending Request</th>
                  <th className="p-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {(salaryData.teachers || []).map((t) => (
                  <tr key={t.teacher_id}>
                    <td className="p-3 font-semibold">{t.teacher_code} - {t.teacher_name}</td>
                    <td className="p-3">{t.bank_name || "-"} {t.bank_account_holder ? `(${t.bank_account_holder})` : ""}</td>
                    <td className="p-3 font-mono">
                      {t.bank_account_number ? `${t.bank_account_number} / ${t.bank_ifsc}` : "No bank saved"}
                      {t.upi_id && <div className="text-royal-700">UPI: {t.upi_id}</div>}
                    </td>
                    <td className="p-3 text-center">
                      {t.pending_request_id ? (
                        <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-bold">
                          {t.pending_month}: Rs. {t.pending_amount?.toLocaleString()}
                        </span>
                      ) : (
                        <span className="text-slate-400">None</span>
                      )}
                    </td>
                    <td className="p-3 text-right">
                      <button
                        type="button"
                        onClick={() =>
                          setSalaryForm((prev) => ({
                            ...prev,
                            teacher_id: String(t.teacher_id),
                            payout_id: t.pending_request_id || null,
                            month_label: t.pending_month || prev.month_label,
                            base_salary: t.pending_amount ? String(t.pending_amount) : prev.base_salary,
                            payment_mode: t.bank_account_number ? "BANK_TRANSFER" : t.upi_id ? "UPI" : "CASH",
                          }))
                        }
                        className="px-3 py-1 rounded bg-emerald-700 text-white font-bold"
                      >
                        Select &amp; Pay
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="bg-white rounded-lg shadow-sm border border-slate-300 overflow-x-auto">
            <div className="p-4 border-b font-bold text-navy-900 text-sm">Processed Salary Payout Ledger</div>
            <table className="w-full text-xs">
              <thead className="bg-slate-100 uppercase">
                <tr>
                  <th className="p-3 text-left">Slip No</th>
                  <th className="p-3 text-left">Teacher</th>
                  <th className="p-3 text-left">Month</th>
                  <th className="p-3 text-center">Net Paid</th>
                  <th className="p-3 text-center">Mode / UTR</th>
                  <th className="p-3 text-center">Status</th>
                  <th className="p-3 text-right">Slip PDF / Notify</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {(salaryData.payouts || []).map((p) => (
                  <tr key={p.id}>
                    <td className="p-3 font-mono font-bold text-royal-700">{p.slip_number || "-"}</td>
                    <td className="p-3 font-semibold">{p.teacher_code} - {p.teacher_name}</td>
                    <td className="p-3">{p.month_label}</td>
                    <td className="p-3 text-center font-bold">Rs. {p.net_amount.toLocaleString()}</td>
                    <td className="p-3 text-center">{p.payment_mode} {p.transaction_reference ? `(${p.transaction_reference})` : ""}</td>
                    <td className="p-3 text-center">
                      <span className={`px-2 py-0.5 rounded font-bold ${p.status === "PAID" ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
                        {p.status}
                      </span>
                    </td>
                    <td className="p-3 text-right space-x-2 whitespace-nowrap">
                      {p.status === "PAID" && (
                        <>
                          <button
                            type="button"
                            onClick={() => openAuthorizedPdf(`/api/admin/salaries/${p.id}/slip-pdf`, `AK_SalarySlip_${p.id}.pdf`)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-navy-900 text-white font-bold"
                          >
                            <Download className="w-3.5 h-3.5" /> Slip PDF
                          </button>
                          {p.sms_url && <a href={p.sms_url} className="px-2 py-1 rounded bg-royal-600 text-white font-bold">SMS</a>}
                          {p.whatsapp_url && <a href={p.whatsapp_url} target="_blank" rel="noreferrer" className="px-2 py-1 rounded bg-emerald-600 text-white font-bold">WhatsApp</a>}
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

      {/* EXAMINATIONS */}
      {tab === "examinations" && (
        <div className="space-y-6">
          <form onSubmit={handleCreateExam} className="bg-white rounded-2xl p-5 shadow-sm border space-y-4">
            <h3 className="font-bold text-navy-900">Create Examination & Timetable</h3>
            <div className="grid sm:grid-cols-4 gap-3">
              <input required placeholder="Exam Name (e.g. Unit Test 2)" value={examForm.name} onChange={(e) => setExamForm({ ...examForm, name: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
              <select required value={examForm.class_id} onChange={(e) => setExamForm({ ...examForm, class_id: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                <option value="">Select Class</option>
                {classes.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.section})</option>)}
              </select>
              <input type="date" required value={examForm.start_date} onChange={(e) => setExamForm({ ...examForm, start_date: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
              <input type="date" required value={examForm.end_date} onChange={(e) => setExamForm({ ...examForm, end_date: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-slate-600 uppercase">Subject Schedule Rows</span>
                <button
                  type="button"
                  onClick={() => setExamForm({ ...examForm, subjects: [...examForm.subjects, { subject_id: "", exam_date: examForm.start_date || "", start_time: "10:00 AM", duration_minutes: 90, max_marks: 100, passing_marks: 35 }] })}
                  className="text-xs font-semibold text-royal-600"
                >
                  + Add Subject Row
                </button>
              </div>
              {examForm.subjects.map((sub, idx) => (
                <div key={idx} className="grid sm:grid-cols-5 gap-2">
                  <select required value={sub.subject_id} onChange={(e) => {
                    const next = [...examForm.subjects];
                    next[idx].subject_id = e.target.value;
                    setExamForm({ ...examForm, subjects: next });
                  }} className="rounded-lg border px-2.5 py-1.5 text-sm">
                    <option value="">Subject</option>
                    {subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                  </select>
                  <input type="date" required value={sub.exam_date} onChange={(e) => {
                    const next = [...examForm.subjects];
                    next[idx].exam_date = e.target.value;
                    setExamForm({ ...examForm, subjects: next });
                  }} className="rounded-lg border px-2.5 py-1.5 text-sm" />
                  <input required placeholder="Time (10:00 AM)" value={sub.start_time} onChange={(e) => {
                    const next = [...examForm.subjects];
                    next[idx].start_time = e.target.value;
                    setExamForm({ ...examForm, subjects: next });
                  }} className="rounded-lg border px-2.5 py-1.5 text-sm" />
                  <input type="number" required placeholder="Duration (min)" value={sub.duration_minutes} onChange={(e) => {
                    const next = [...examForm.subjects];
                    next[idx].duration_minutes = e.target.value;
                    setExamForm({ ...examForm, subjects: next });
                  }} className="rounded-lg border px-2.5 py-1.5 text-sm" />
                  <input type="number" required placeholder="Max Marks" value={sub.max_marks} onChange={(e) => {
                    const next = [...examForm.subjects];
                    next[idx].max_marks = e.target.value;
                    setExamForm({ ...examForm, subjects: next });
                  }} className="rounded-lg border px-2.5 py-1.5 text-sm" />
                </div>
              ))}
            </div>
            <button type="submit" className="px-5 py-2 rounded-xl bg-navy-900 text-white text-sm font-semibold">Create Examination</button>
          </form>

          <div className="space-y-4">
            {exams.map((ex) => (
              <div key={ex.id} className="bg-white rounded-2xl p-5 shadow-sm border">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h4 className="font-bold text-navy-900 text-lg">{ex.name}</h4>
                    <p className="text-xs text-slate-500">{ex.class_name} • {ex.start_date} to {ex.end_date} • Status: {ex.status}</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() => openAuthorizedPdf(`/api/admin/examinations/${ex.id}/timetable-pdf`, `AK_Timetable_${ex.id}.pdf`)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-navy-900 text-white text-xs font-semibold"
                    >
                      <Download className="w-3.5 h-3.5" /> Timetable PDF
                    </button>
                    <button
                      onClick={async () => {
                        await api.put(`/api/admin/examinations/${ex.id}`, { is_timetable_published: !ex.is_timetable_published });
                        loadAll();
                      }}
                      className="px-3 py-1.5 rounded-lg border text-xs font-semibold"
                    >
                      {ex.is_timetable_published ? "Unpublish Timetable" : "Publish Timetable"}
                    </button>
                    {ex.status !== "CANCELLED" && (
                      <button
                        onClick={async () => {
                          if (!window.confirm(`Cancel examination "${ex.name}"?`)) return;
                          await api.put(`/api/admin/examinations/${ex.id}`, { status: "CANCELLED" });
                          loadAll();
                        }}
                        className="px-3 py-1.5 rounded-lg bg-red-50 text-red-600 text-xs font-semibold"
                      >
                        Cancel Exam
                      </button>
                    )}
                  </div>
                </div>
                <div className="mt-3 grid sm:grid-cols-3 gap-2 text-xs">
                  {ex.subjects.map((es) => (
                    <div key={es.id} className="p-2.5 rounded-lg bg-blue-50/70 border border-blue-100">
                      <div className="font-bold text-navy-900">{es.subject_name}</div>
                      <div>{es.exam_date} • {es.start_time} ({es.duration_minutes}m)</div>
                      <div className="text-royal-700 font-semibold">Max Marks: {es.max_marks}</div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* RESULT APPROVALS (CRITICAL WORKFLOW) */}
      {tab === "approvals" && (
        <div className="space-y-4">
          <div className="bg-amber-50 border border-gold-400 rounded-2xl p-4 text-sm text-navy-900 flex flex-wrap items-center justify-between gap-3">
            <div>
              <strong>Official Result Declaration:</strong> Teacher-submitted marks remain <strong>PENDING</strong> until declared by the Administrator. Click <strong>Publish All &amp; Announce Results</strong> to unlock all student results on the shareable <span className="font-mono font-semibold">/results</span> link, auto-post the Result Announcement, and dispatch SMS-formatted WhatsApp messages.
            </div>
            <div className="flex flex-wrap gap-2 shrink-0">
              <button
                onClick={() => {
                  navigator.clipboard?.writeText("https://aktp-portal.netlify.app/results");
                  notify("Shareable Result Portal link copied: https://aktp-portal.netlify.app/results");
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-navy-900 bg-white text-navy-900 text-xs font-bold"
              >
                <Copy className="w-4 h-4" /> Copy Shareable Result Link
              </button>
              {pendingCount > 0 && (
                <button
                  onClick={handlePublishAllPending}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-bold shadow"
                >
                  <Check className="w-4 h-4" /> Publish All ({pendingCount}) &amp; Announce Results
                </button>
              )}
              <button
                onClick={() => handleDownloadReport("examination_results", "pdf")}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-navy-900 text-white text-xs font-bold"
              >
                <Download className="w-4 h-4" /> Print Overall Signed Marks PDF
              </button>
            </div>
          </div>
          {publishDispatches.length > 0 && (
            <div className="bg-emerald-50 border border-emerald-300 rounded-2xl p-4 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-bold text-emerald-900 text-sm">
                  SMS-Formatted Result Alerts Ready / Dispatched ({publishDispatches.length})
                </div>
                <div className="flex gap-2">
                  {groupSummary && (
                    <button
                      onClick={() => {
                        navigator.clipboard?.writeText(`AK TUITION OFFICIAL RESULTS DECLARED\n${groupSummary}\nCheck & Download Signed Marks Card: https://aktp-portal.netlify.app/results`);
                        notify("All results summary copied — ready to paste into WhatsApp Group!");
                      }}
                      className="px-3 py-1 rounded-lg bg-navy-900 text-white text-xs font-bold"
                    >
                      Copy All Results for WhatsApp Group
                    </button>
                  )}
                  <button onClick={() => setPublishDispatches([])} className="text-xs text-slate-500 hover:underline">Dismiss</button>
                </div>
              </div>
              <div className="space-y-1.5">
                {publishDispatches.map((d, idx) => (
                  <div key={idx} className="p-2.5 rounded-lg bg-white border flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div>
                      <strong>{d.student_name}</strong> ({d.student_code}) • <span className="uppercase">{d.target}</span>: <strong className="font-mono">{d.phone}</strong>
                      <span className={`ml-2 px-1.5 py-0.5 rounded font-bold ${d.status === "SENT" ? "bg-emerald-100 text-emerald-800" : "bg-blue-50 text-royal-700"}`}>
                        {d.status === "SENT" ? "AUTO SENT" : "READY"}
                      </span>
                    </div>
                    <div className="flex gap-2">
                      {d.whatsapp_url && (
                        <a href={d.whatsapp_url} target="_blank" rel="noreferrer" className="px-3 py-1 rounded-lg bg-emerald-600 text-white font-bold">
                          Send WhatsApp
                        </a>
                      )}
                      {d.sms_url && (
                        <a href={d.sms_url} className="px-3 py-1 rounded-lg bg-navy-900 text-white font-bold">
                          Send SMS
                        </a>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
          {approvals.length === 0 ? (
            <div className="bg-white rounded-2xl p-8 text-center text-slate-500 border">No marks submissions found yet.</div>
          ) : (
            approvals.map((ap) => (
              <div key={ap.id} className="bg-white rounded-2xl p-5 shadow-sm border space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold ${
                      ap.status === "PUBLISHED" ? "bg-emerald-100 text-emerald-800" :
                      ap.status === "REJECTED" ? "bg-red-100 text-red-700" : "bg-amber-100 text-amber-800"
                    }`}>
                      {ap.status}
                    </span>
                    <h4 className="font-bold text-navy-900 text-lg mt-1">{ap.examination_name} — {ap.subject_name}</h4>
                    <p className="text-xs text-slate-500">
                      {ap.class_name} • Submitted by {ap.submitted_by} on {ap.submitted_date.slice(0, 10)}
                      {ap.approved_by && ` • Reviewed by ${ap.approved_by}`}
                    </p>
                    {ap.rejection_reason && <p className="text-xs text-red-600 mt-1">Rejection Reason: {ap.rejection_reason}</p>}
                  </div>
                  {ap.status === "PENDING" && (
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        placeholder="Rejection reason (if rejecting)"
                        value={rejectReasonMap[ap.id] || ""}
                        onChange={(e) => setRejectReasonMap({ ...rejectReasonMap, [ap.id]: e.target.value })}
                        className="rounded-lg border px-3 py-1.5 text-xs min-w-[210px]"
                      />
                      <button
                        onClick={() => handleReviewApproval(ap.id, "APPROVE")}
                        className="inline-flex items-center gap-1 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold"
                      >
                        <Check className="w-4 h-4" /> Approve & Publish
                      </button>
                      <button
                        onClick={() => handleReviewApproval(ap.id, "REJECT")}
                        className="inline-flex items-center gap-1 px-3 py-2 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-bold"
                      >
                        <X className="w-4 h-4" /> Reject
                      </button>
                    </div>
                  )}
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs border">
                    <thead className="bg-slate-100">
                      <tr>
                        <th className="p-2 text-left">Student ID</th>
                        <th className="p-2 text-left">Name</th>
                        <th className="p-2 text-center">Obtained / Max</th>
                        <th className="p-2 text-center">Grade</th>
                        <th className="p-2 text-left">Remarks</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y">
                      {ap.marks.map((m) => (
                        <tr key={m.id}>
                          <td className="p-2 font-mono font-bold">{m.student_code}</td>
                          <td className="p-2">{m.student_name}</td>
                          <td className="p-2 text-center font-bold">{m.marks_obtained} / {m.max_marks}</td>
                          <td className="p-2 text-center">{m.grade}</td>
                          <td className="p-2">{m.remarks}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ))
          )}

          <RevaluationReviewPanel revals={revals} apiPrefix="/api/admin" onReviewed={loadAll} notify={notify} />
        </div>
      )}

      {/* DEDICATED REVALUATION, RE-TOTALLING & SCANNED ANSWER SCRIPT TAB */}
      {tab === "revaluations" && (
        <div className="space-y-4">
          <RevaluationReviewPanel revals={revals} apiPrefix="/api/admin" onReviewed={loadAll} notify={notify} />
        </div>
      )}

      {/* NOTIFICATIONS (WHATSAPP & SMS ALERTS + PARENT ENQUIRIES INBOX) */}
      {tab === "notifications" && (
        <div className="space-y-6">
          <div className="bg-white rounded-2xl p-5 shadow-sm border-2 border-[#081B4B] space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-extrabold text-navy-900 text-base">
                  Incoming Parent &amp; Student Enquiries ({inquiries.length})
                </h3>
                <p className="text-xs text-slate-600">
                  Every enquiry submitted on <strong>/enquiry</strong> appears here cleanly and opens WhatsApp directly to your official number.
                </p>
              </div>
              <span className="px-3 py-1 rounded-full bg-amber-100 text-amber-900 text-xs font-extrabold">
                New: {newInquiriesCount}
              </span>
            </div>
            {inquiries.length === 0 ? (
              <div className="p-4 rounded-xl bg-slate-50 border text-xs text-slate-500 text-center">
                No website/WhatsApp parent enquiries received yet.
              </div>
            ) : (
              <div className="divide-y border rounded-xl max-h-96 overflow-y-auto">
                {inquiries.map((iq) => (
                  <div key={iq.id} className="p-3.5 flex flex-wrap items-start justify-between gap-3 text-xs bg-white hover:bg-slate-50">
                    <div className="space-y-1 min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono font-bold text-[#081B4B] bg-blue-50 px-2 py-0.5 rounded">#AKENQ-{iq.id}</span>
                        <span
                          className={`px-2 py-0.5 rounded-full font-extrabold text-[10px] ${
                            iq.status === "NEW"
                              ? "bg-amber-100 text-amber-900"
                              : iq.status === "ADMITTED"
                              ? "bg-emerald-100 text-emerald-800"
                              : "bg-blue-100 text-blue-800"
                          }`}
                        >
                          {iq.status}
                        </span>
                        <span className="font-bold text-navy-900 text-sm">{iq.parent_name}</span>
                        {iq.student_name && <span className="text-slate-600">Student: <strong>{iq.student_name}</strong></span>}
                        {iq.student_class && <span className="px-2 py-0.5 rounded bg-slate-100 font-semibold">{iq.student_class}</span>}
                      </div>
                      <div className="text-slate-700">
                        Phone: <strong className="font-mono">{iq.phone}</strong>
                        {iq.email && <span> • {iq.email}</span>}
                        <span className="ml-2 text-slate-400">({iq.created_at_label})</span>
                      </div>
                      <p className="text-slate-800 bg-slate-50 rounded-lg px-2.5 py-1.5 border">{iq.message}</p>
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                      {iq.whatsapp_reply_url && (
                        <a
                          href={iq.whatsapp_reply_url}
                          target="_blank"
                          rel="noreferrer"
                          className="px-3 py-1.5 rounded-lg bg-[#25D366] hover:bg-[#1ebd59] text-white font-bold inline-flex items-center gap-1"
                        >
                          <Send className="w-3 h-3" /> WhatsApp Parent
                        </a>
                      )}
                      {iq.status !== "CONTACTED" && (
                        <button
                          type="button"
                          onClick={async () => {
                            await api.patch(`/api/admin/inquiries/${iq.id}`, { status: "CONTACTED" });
                            notify(`Enquiry #AKENQ-${iq.id} marked Contacted.`);
                            loadAll();
                          }}
                          className="px-2.5 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-bold"
                        >
                          Mark Contacted
                        </button>
                      )}
                      {iq.status !== "ADMITTED" && (
                        <button
                          type="button"
                          onClick={async () => {
                            await api.patch(`/api/admin/inquiries/${iq.id}`, { status: "ADMITTED" });
                            notify(`Enquiry #AKENQ-${iq.id} marked Admitted.`);
                            loadAll();
                          }}
                          className="px-2.5 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white font-bold"
                        >
                          Admitted
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={async () => {
                          if (!window.confirm(`Delete enquiry #AKENQ-${iq.id}?`)) return;
                          await api.delete(`/api/admin/inquiries/${iq.id}`);
                          notify(`Enquiry #AKENQ-${iq.id} deleted.`);
                          loadAll();
                        }}
                        className="p-1.5 rounded-lg bg-red-50 hover:bg-red-100 text-red-700"
                        title="Delete Enquiry"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
          <div className="bg-white rounded-2xl p-4 border space-y-2">
            <div className="flex flex-wrap items-center gap-3 text-xs">
              <strong className="text-sm text-navy-900">Automated Delivery Status:</strong>
              <span className={`px-2.5 py-1 rounded-full font-bold ${notifData.mode?.whatsapp_live ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
                WhatsApp: {notifData.mode?.whatsapp_live ? "LIVE AUTO-SEND (NO CHROME)" : "NO GATEWAY CONNECTED (USE SETTINGS)"}
              </span>
              <span className={`px-2.5 py-1 rounded-full font-bold ${notifData.mode?.sms_live ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
                Bulk SMS: {notifData.mode?.sms_live ? "LIVE AUTO-SEND" : "NOT CONFIGURED"}
              </span>
              <span className={`px-2.5 py-1 rounded-full font-bold ${notifData.mode?.group_live ? "bg-emerald-100 text-emerald-800" : "bg-blue-50 text-royal-700"}`}>
                Group Broadcast: {notifData.mode?.group_live ? "LIVE AUTO-GROUP ACTIVE" : "IN-PORTAL AUTO FEED ACTIVE"}
              </span>
            </div>
            {!notifData.mode?.whatsapp_live && !notifData.mode?.sms_live && (
              <p className="text-[11px] text-amber-800">
                To automatically deliver results &amp; absence messages directly to registered parent phones in bulk without opening WhatsApp in Chrome, connect a WhatsApp Webhook URL / Cloud API or SMS Webhook / MSG91 key in <strong>Settings -&gt; Automatic Gateway</strong>.
              </p>
            )}
          </div>

          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                const res = await api.post("/api/admin/notifications/dispatch", {
                  ...notifForm,
                  class_id: notifForm.class_id ? Number(notifForm.class_id) : null,
                });
                notify(`Prepared / dispatched ${res.data.dispatched_count} notification(s) below.`);
                loadAll();
              } catch (err) {
                notify(err.response?.data?.detail || "Dispatch failed.", "error");
              }
            }}
            className="bg-white rounded-2xl p-5 shadow-sm border space-y-3"
          >
            <h3 className="font-bold text-navy-900">Send Parent Notification (WhatsApp / SMS)</h3>
            <div className="grid sm:grid-cols-3 gap-3">
              <select value={notifForm.notification_type} onChange={(e) => setNotifForm({ ...notifForm, notification_type: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                <option value="TEST_REMINDER">Test Reminder</option>
                <option value="EXAM_TIMETABLE">Exam Timetable Update</option>
                <option value="HOLIDAY">Holiday Announcement</option>
                <option value="PARENT_MEETING">Parent Meeting</option>
                <option value="ANNOUNCEMENT">Academic Announcement</option>
              </select>
              <select value={notifForm.channel} onChange={(e) => setNotifForm({ ...notifForm, channel: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                <option value="WHATSAPP">WhatsApp</option>
                <option value="SMS">SMS</option>
                <option value="BOTH">Both WhatsApp & SMS</option>
              </select>
              <select value={notifForm.class_id} onChange={(e) => setNotifForm({ ...notifForm, class_id: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                <option value="">All Active Students</option>
                {classes.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.section})</option>)}
              </select>
            </div>
            <textarea
              required
              rows={3}
              value={notifForm.message}
              onChange={(e) => setNotifForm({ ...notifForm, message: e.target.value })}
              placeholder="Message text (supports {student_name} and {student_code} placeholders)..."
              className="w-full rounded-lg border px-3 py-2 text-sm"
            />
            <button type="submit" className="px-5 py-2 rounded-xl bg-navy-900 text-white text-sm font-semibold">Dispatch Notifications</button>
          </form>

          <div className="bg-white rounded-2xl shadow-sm border overflow-x-auto">
            <div className="p-4 border-b flex flex-wrap items-center justify-between gap-2">
              <div className="font-bold text-navy-900">Auto-Workflow Group Feed &amp; Notification History</div>
              <div className="inline-flex rounded-lg border p-0.5 bg-slate-50 text-xs font-bold">
                <button
                  type="button"
                  onClick={() => setNotifFilter("ALL")}
                  className={`px-3 py-1 rounded-md ${notifFilter === "ALL" ? "bg-navy-900 text-white" : "text-slate-600"}`}
                >
                  All Logs
                </button>
                <button
                  type="button"
                  onClick={() => setNotifFilter("GROUP")}
                  className={`px-3 py-1 rounded-md ${notifFilter === "GROUP" ? "bg-navy-900 text-white" : "text-slate-600"}`}
                >
                  Group Auto-Workflow ({notifData.notifications.filter((x) => x.channel === "GROUP").length})
                </button>
              </div>
            </div>
            <table className="w-full text-xs">
              <thead className="bg-slate-100 uppercase">
                <tr>
                  <th className="p-3 text-left">Time</th>
                  <th className="p-3 text-left">Phone / Group</th>
                  <th className="p-3 text-left">Channel</th>
                  <th className="p-3 text-left">Type</th>
                  <th className="p-3 text-left">Status / Provider</th>
                  <th className="p-3 text-left">Message &amp; Delivery Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {notifData.notifications
                  .filter((n) => notifFilter === "ALL" || n.channel === "GROUP")
                  .map((n) => (
                  <tr key={n.id}>
                    <td className="p-3 whitespace-nowrap">{n.created_at.slice(0, 16).replace("T", " ")}</td>
                    <td className="p-3 font-mono">{n.recipient_phone}</td>
                    <td className="p-3 font-bold">{n.channel}</td>
                    <td className="p-3">{n.notification_type}</td>
                    <td className="p-3">
                      <span className={`px-2 py-0.5 rounded font-bold ${
                        n.status === "SENT" ? "bg-emerald-100 text-emerald-800" :
                        n.status === "DISPATCH_READY" ? "bg-blue-50 text-royal-700" : "bg-red-100 text-red-700"
                      }`}>
                        {n.status}
                      </span>
                      <div className="text-[10px] text-slate-500 mt-0.5">{n.provider}</div>
                    </td>
                    <td className="p-3 space-y-1.5">
                      <div>{n.message}</div>
                      <div className="flex flex-wrap gap-2">
                        {n.whatsapp_url && (
                          <a href={n.whatsapp_url} target="_blank" rel="noreferrer" className="px-2.5 py-0.5 rounded bg-emerald-600 text-white text-[11px] font-bold">
                            Send WhatsApp
                          </a>
                        )}
                        {n.sms_url && (
                          <a href={n.sms_url} className="px-2.5 py-0.5 rounded bg-navy-900 text-white text-[11px] font-bold">
                            Send SMS
                          </a>
                        )}
                      </div>
                      {n.error_detail && <div className="text-[11px] text-amber-700 mt-0.5">{n.error_detail}</div>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* CERTIFICATES REVIEW & PUBLISH */}
      {tab === "certificates" && (
        <div className="space-y-6">
          <div className="bg-white rounded-2xl p-5 shadow-sm border space-y-4">
            <div>
              <h3 className="font-bold text-navy-900 text-lg">Student Certificates — Review, Preview PDF, Approve &amp; Publish</h3>
              <p className="text-xs text-slate-600">
                Review Course Completion, Highest Scoring, and Good Attendance certificates created by teachers. Preview PDFs with AK Official Seal, then Approve &amp; Publish to make them live in Student Portal &amp; send WhatsApp/SMS verification links.
              </p>
            </div>
            {certificates.length === 0 ? (
              <p className="text-sm text-slate-500">No student certificates submitted by teachers yet.</p>
            ) : (
              <div className="space-y-3 text-xs">
                {certificates.map((c) => (
                  <div key={c.id} className="p-4 rounded-xl bg-slate-50 border space-y-2.5">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono font-bold text-navy-900">{c.certificate_code}</span>
                          <span
                            className={`px-2 py-0.5 rounded font-bold uppercase ${
                              c.status === "PUBLISHED"
                                ? "bg-emerald-100 text-emerald-800"
                                : c.status === "REJECTED"
                                ? "bg-red-100 text-red-700"
                                : "bg-amber-100 text-amber-800"
                            }`}
                          >
                            {c.status}
                          </span>
                          <span className="px-2 py-0.5 rounded bg-blue-50 text-royal-700 font-semibold">
                            {c.certificate_type.replace(/_/g, " ")}
                          </span>
                        </div>
                        <div className="text-sm font-bold text-navy-900 mt-1">
                          {c.student_name} {c.student_code ? `(${c.student_code})` : ""} — {c.title}
                        </div>
                        <div className="text-slate-600 mt-0.5">
                          {c.class_name || "All Batches"} {c.score_or_attendance ? `• ${c.score_or_attendance}` : ""} {c.student_phone ? `• Phone: ${c.student_phone}` : ""} • Created by: {c.created_by_name}
                        </div>
                        {c.achievement_details && <p className="text-slate-700 mt-1">{c.achievement_details}</p>}
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          onClick={() => openAuthorizedPdf(`/api/admin/certificates/${c.id}/pdf`, `AK_Certificate_${c.certificate_code}.pdf`)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-navy-900 text-white font-bold"
                        >
                          <Download className="w-3.5 h-3.5" /> View / Open PDF
                        </button>
                        {c.status === "PUBLISHED" && (
                          <a
                            href={`/verify?cert=${encodeURIComponent(c.certificate_code)}`}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 text-white font-bold"
                          >
                            <ExternalLink className="w-3.5 h-3.5" /> Verify Page
                          </a>
                        )}
                        <button
                          type="button"
                          onClick={async () => {
                            await api.delete(`/api/admin/certificates/${c.id}`);
                            notify("Certificate deleted.");
                            loadAll();
                          }}
                          className="p-1.5 rounded-lg bg-red-50 text-red-600 hover:bg-red-100"
                          title="Delete Certificate"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </div>

                    {c.status === "PENDING" && (
                      <div className="flex flex-wrap items-center gap-2 pt-2 border-t">
                        <input
                          placeholder="Optional remarks for Student / Teacher"
                          value={certRemarksMap[c.id] || ""}
                          onChange={(e) => setCertRemarksMap({ ...certRemarksMap, [c.id]: e.target.value })}
                          className="rounded-lg border px-3 py-1.5 text-xs min-w-[220px] bg-white"
                        />
                        <button
                          type="button"
                          onClick={async () => {
                            const res = await api.post(`/api/admin/certificates/${c.id}/review`, {
                              action: "APPROVE",
                              reviewer_remarks: certRemarksMap[c.id] || null,
                              send_notifications: true,
                            });
                            notify(res.data.message);
                            setCertDispatches(res.data.dispatches || []);
                            loadAll();
                          }}
                          className="inline-flex items-center gap-1 px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-bold"
                        >
                          <Check className="w-3.5 h-3.5" /> Approve &amp; Publish Certificate
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            const res = await api.post(`/api/admin/certificates/${c.id}/review`, {
                              action: "REJECT",
                              reviewer_remarks: certRemarksMap[c.id] || "Needs revision",
                              send_notifications: false,
                            });
                            notify(res.data.message);
                            loadAll();
                          }}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white font-bold"
                        >
                          <X className="w-3.5 h-3.5" /> Reject
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}

            {certDispatches.length > 0 && (
              <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 space-y-2 text-xs">
                <div className="font-bold text-emerald-900">Certificate Notification Links Ready</div>
                {certDispatches.map((d, i) => (
                  <div key={i} className="flex flex-wrap items-center justify-between gap-2 bg-white p-2 rounded border">
                    <span>Phone: <strong>{d.phone}</strong></span>
                    <div className="flex gap-2">
                      <a href={d.whatsapp_url} target="_blank" rel="noreferrer" className="px-2.5 py-1 rounded bg-emerald-600 text-white font-bold">Send WhatsApp</a>
                      <a href={d.sms_url} className="px-2.5 py-1 rounded bg-navy-900 text-white font-bold">Send SMS</a>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ANNOUNCEMENTS & OFFICIAL CIRCULARS (PDF) */}
      {tab === "announcements" && (
        <div className="space-y-6">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const res = await api.post("/api/admin/announcements", {
                ...annForm,
                class_id: annForm.class_id ? Number(annForm.class_id) : null,
                reference_number: annForm.reference_number.trim() || null,
                event_date: annForm.event_date || null,
                image_path: annForm.image_path || null,
              });
              notify(`Official circular published (${res.data.reference_number})!`);
              setCircDispatches(res.data.dispatches || []);
              setAnnForm({
                title: "",
                category: "NOTICE",
                reference_number: "",
                is_official_circular: true,
                send_pdf_notifications: false,
                class_id: "",
                content: "",
                event_date: "",
                target_audience: "PUBLIC",
                is_featured: false,
                image_path: "",
              });
              loadAll();
            }}
            className="bg-white rounded-2xl p-5 shadow-sm border space-y-3"
          >
            <div>
              <h3 className="font-bold text-navy-900 text-lg">Publish Official Notification / Exam Circular (PDF Format) &amp; News</h3>
              <p className="text-xs text-slate-600">
                Creates an official signed PDF circular (like board/exam notifications for Result Declaration, Exam Timetable, or Holidays) displayed directly on the Front Portal with one-click PDF Download and WhatsApp/SMS dispatch.
              </p>
            </div>
            <div className="grid sm:grid-cols-4 gap-3">
              <input required placeholder="Circular / Notice Subject Title" value={annForm.title} onChange={(e) => setAnnForm({ ...annForm, title: e.target.value })} className="sm:col-span-2 rounded-lg border px-3 py-2 text-sm" />
              <select value={annForm.category} onChange={(e) => setAnnForm({ ...annForm, category: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                <option value="RESULT">Result Declaration Notification</option>
                <option value="EXAM_DATE">Official Exam Notification</option>
                <option value="TEST_SCHEDULE">Test Schedule Circular</option>
                <option value="NOTICE">Official General Circular</option>
                <option value="HOLIDAY">Holiday Notification</option>
                <option value="PARENT_MEETING">Parent Meeting Circular</option>
                <option value="ADMISSION">Admission Notification</option>
                <option value="ACADEMIC_EVENT">Academic Event</option>
                <option value="NEWS">Latest News</option>
              </select>
              <input type="date" value={annForm.event_date} onChange={(e) => setAnnForm({ ...annForm, event_date: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
            </div>
            <div className="grid sm:grid-cols-3 gap-3 text-sm">
              <input
                placeholder="Official Ref No. (auto-generated if blank)"
                value={annForm.reference_number}
                onChange={(e) => setAnnForm({ ...annForm, reference_number: e.target.value })}
                className="rounded-lg border px-3 py-2"
              />
              <select value={annForm.target_audience} onChange={(e) => setAnnForm({ ...annForm, target_audience: e.target.value })} className="rounded-lg border px-3 py-2">
                <option value="PUBLIC">Front Page &amp; All Visitors (PUBLIC)</option>
                <option value="ALL">All Students, Parents &amp; Staff</option>
                <option value="STUDENTS">Students Only</option>
                <option value="PARENTS">Parents Only</option>
              </select>
              <select value={annForm.class_id} onChange={(e) => setAnnForm({ ...annForm, class_id: e.target.value })} className="rounded-lg border px-3 py-2">
                <option value="">Target All Classes for WA/SMS PDF</option>
                {classes.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.section})</option>)}
              </select>
            </div>
            <textarea required rows={4} placeholder="Write complete official notification details (results declared, timetable instructions, dates, verification notes)..." value={annForm.content} onChange={(e) => setAnnForm({ ...annForm, content: e.target.value })} className="w-full rounded-lg border px-3 py-2 text-sm" />
            <div className="flex flex-wrap gap-4 text-xs font-semibold text-navy-900">
              <label className="inline-flex items-center gap-2">
                <input type="checkbox" checked={annForm.is_official_circular} onChange={(e) => setAnnForm({ ...annForm, is_official_circular: e.target.checked })} />
                Generate Official Signed Circular PDF (with Ref No., AK Seal &amp; Director Signature)
              </label>
              <label className="inline-flex items-center gap-2">
                <input type="checkbox" checked={annForm.send_pdf_notifications} onChange={(e) => setAnnForm({ ...annForm, send_pdf_notifications: e.target.checked })} />
                Send Official PDF Link to Student/Parent WhatsApp &amp; Group immediately
              </label>
            </div>
            <div className="grid sm:grid-cols-2 gap-3 p-3 rounded-xl bg-slate-50 border text-xs items-center">
              <div>
                <label className="block font-bold text-navy-900 mb-1">Upload News / Event / Student Photo (Optional, max 2 MB)</label>
                <input
                  type="file"
                  accept="image/*"
                  onChange={async (e) => {
                    const file = e.target.files?.[0];
                    if (!file) return;
                    try {
                      const fd = new FormData();
                      fd.append("file", file);
                      const res = await api.post("/api/admin/announcements/upload-photo", fd);
                      setAnnForm((prev) => ({ ...prev, image_path: res.data.image_path }));
                      notify("News photo attached.");
                    } catch (err) {
                      notify(err.response?.data?.detail || "Could not upload photo.", "error");
                    }
                  }}
                  className="text-xs"
                />
              </div>
              <div>
                <label className="block font-bold text-navy-900 mb-1">Or Select Existing Student Photo</label>
                <select
                  value={annForm.image_path && students.some((s) => s.photo_path === annForm.image_path) ? annForm.image_path : ""}
                  onChange={(e) => setAnnForm((prev) => ({ ...prev, image_path: e.target.value }))}
                  className="w-full rounded-lg border px-2.5 py-1.5 bg-white"
                >
                  <option value="">-- Choose a student photo (optional) --</option>
                  {students.filter((s) => s.photo_path).map((s) => (
                    <option key={s.id} value={s.photo_path}>
                      {s.student_code} - {s.student_name}
                    </option>
                  ))}
                </select>
              </div>
              {annForm.image_path && (
                <div className="sm:col-span-2 flex items-center gap-3 pt-1">
                  <img src={resolveAssetUrl(annForm.image_path)} alt="Preview" className="w-14 h-14 rounded-xl object-cover border" />
                  <span className="text-emerald-700 font-semibold">Photo attached to news item</span>
                  <button
                    type="button"
                    onClick={() => setAnnForm((prev) => ({ ...prev, image_path: "" }))}
                    className="px-2 py-1 rounded bg-red-50 text-red-600 font-semibold"
                  >
                    Remove Photo
                  </button>
                </div>
              )}
            </div>
            <button type="submit" className="px-5 py-2 rounded-xl bg-navy-900 text-white text-sm font-semibold">Publish Announcement</button>
          </form>

          {circDispatches.length > 0 && (
            <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4 space-y-2 text-xs">
              <div className="font-bold text-emerald-900">Official Circular PDF Dispatch Links ({circDispatches.length} Contacts)</div>
              <div className="max-h-48 overflow-y-auto space-y-1.5">
                {circDispatches.map((d, idx) => (
                  <div key={idx} className="bg-white p-2 rounded border flex flex-wrap items-center justify-between gap-2">
                    <span><strong>{d.student_name}</strong> ({d.student_code}) • {d.phone}</span>
                    <div className="flex gap-2">
                      <a href={d.whatsapp_url} target="_blank" rel="noreferrer" className="px-2.5 py-1 rounded bg-emerald-600 text-white font-bold">Send WhatsApp</a>
                      <a href={d.sms_url} className="px-2.5 py-1 rounded bg-navy-900 text-white font-bold">Send SMS</a>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="grid md:grid-cols-2 gap-4">
            {announcements.map((a) => (
              <div key={a.id} className="bg-white rounded-2xl p-4 shadow-sm border flex flex-col justify-between gap-3">
                <div className="flex justify-between gap-3">
                  <div className="flex gap-3 min-w-0">
                    {a.image_path && (
                      <img
                        src={resolveAssetUrl(a.image_path)}
                        alt={a.title}
                        className="w-16 h-16 rounded-xl object-cover border shrink-0"
                      />
                    )}
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-blue-50 text-royal-700">{a.category}</span>
                        {a.reference_number && (
                          <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-amber-50 text-amber-900 border border-amber-200">
                            {a.reference_number}
                          </span>
                        )}
                      </div>
                      <h4 className="font-bold text-navy-900 mt-1">{a.title}</h4>
                      <p className="text-xs text-slate-600 mt-1 whitespace-pre-line">{a.content}</p>
                      {a.event_date && <div className="text-[11px] text-slate-400 mt-1">Event Date: {a.event_date}</div>}
                    </div>
                  </div>
                  <button
                    onClick={async () => {
                      await api.delete(`/api/admin/announcements/${a.id}`);
                      loadAll();
                    }}
                    className="p-2 h-fit rounded-lg bg-red-50 text-red-600 shrink-0"
                    title="Delete Notice"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
                <div className="flex flex-wrap gap-2 pt-2 border-t text-xs">
                  {a.pdf_url && (
                    <button
                      type="button"
                      onClick={() => openAuthorizedPdf(a.pdf_url, `AK_Official_Circular_${a.id}.pdf`)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-navy-900 text-white font-bold"
                    >
                      <Download className="w-3.5 h-3.5" /> View Official Circular PDF
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={async () => {
                      const res = await api.post(`/api/admin/announcements/${a.id}/send-pdf`, {
                        channel: "BOTH",
                        class_id: annForm.class_id ? Number(annForm.class_id) : null,
                      });
                      notify(res.data.message);
                      setCircDispatches(res.data.dispatches || []);
                    }}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-bold"
                  >
                    <Send className="w-3.5 h-3.5" /> Send Circular PDF (WA/SMS)
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 13 ADMIN REPORTS */}
      {tab === "reports" && (
        <div className="space-y-6">
          <div className="bg-white rounded-2xl p-5 shadow-sm border space-y-3">
            <h3 className="font-bold text-navy-900">Report Filters</h3>
            <div className="grid sm:grid-cols-3 lg:grid-cols-6 gap-3">
              <select value={reportFilters.class_id} onChange={(e) => setReportFilters({ ...reportFilters, class_id: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                <option value="">All Classes</option>
                {classes.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.section})</option>)}
              </select>
              <select value={reportFilters.student_id} onChange={(e) => setReportFilters({ ...reportFilters, student_id: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                <option value="">All Students</option>
                {students.map((s) => <option key={s.id} value={s.id}>{s.student_code} - {s.student_name}</option>)}
              </select>
              <select value={reportFilters.examination_id} onChange={(e) => setReportFilters({ ...reportFilters, examination_id: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                <option value="">All Examinations</option>
                {exams.map((ex) => <option key={ex.id} value={ex.id}>{ex.name}</option>)}
              </select>
              <select value={reportFilters.subject_id} onChange={(e) => setReportFilters({ ...reportFilters, subject_id: e.target.value })} className="rounded-lg border px-3 py-2 text-sm">
                <option value="">All Subjects</option>
                {subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
              <input type="date" value={reportFilters.start_date} onChange={(e) => setReportFilters({ ...reportFilters, start_date: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
              <input type="date" value={reportFilters.end_date} onChange={(e) => setReportFilters({ ...reportFilters, end_date: e.target.value })} className="rounded-lg border px-3 py-2 text-sm" />
            </div>
          </div>

          <div className="bg-gradient-to-r from-[#081B4B] to-[#1E40AF] text-white rounded-2xl p-5 shadow-md border-b-4 border-[#C9A227] flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-[11px] font-bold uppercase tracking-wider text-amber-300">Single Shareable Poster / Gazette Link</div>
              <h4 className="font-extrabold text-base">One-Link Overall Student Mark Sheet (Individual Subject Columns)</h4>
              <p className="text-xs text-blue-100 mt-0.5">
                Share one direct link so anyone can view or download the Banner Poster Mark Sheet PDF with every subject column &amp; student marks aligned below.
              </p>
            </div>
            <div className="flex flex-wrap gap-2 text-xs font-bold">
              <button
                type="button"
                onClick={() => {
                  const qs = new URLSearchParams({ include_pending: "false" });
                  if (reportFilters.class_id) qs.set("class_id", reportFilters.class_id);
                  if (reportFilters.examination_id) qs.set("examination_id", reportFilters.examination_id);
                  const url = `${window.location.origin}/api/public/overall-marksheet/pdf?${qs.toString()}`;
                  navigator.clipboard?.writeText(url);
                  notify(`One-Click Overall Mark Sheet PDF Link copied: ${url}`);
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white"
              >
                <Copy className="w-3.5 h-3.5" /> Copy One-Click PDF Link
              </button>
              <a
                href={`/overall-marksheet?${new URLSearchParams({
                  ...(reportFilters.class_id ? { class_id: reportFilters.class_id } : {}),
                  ...(reportFilters.examination_id ? { examination_id: reportFilters.examination_id } : {}),
                  include_pending: "false",
                }).toString()}`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#C9A227] text-[#081B4B]"
              >
                <ExternalLink className="w-3.5 h-3.5" /> Open Poster Page
              </a>
            </div>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {REPORT_LIST.map((r) => (
              <div key={r.id} className="bg-white rounded-2xl p-4 shadow-sm border flex flex-col justify-between gap-3">
                <div className="font-bold text-navy-900 text-sm">{r.label}</div>
                <div className="flex gap-2">
                  <button
                    onClick={() => handleDownloadReport(r.id, "pdf")}
                    className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-navy-900 text-white text-xs font-semibold"
                  >
                    <Download className="w-3.5 h-3.5" /> PDF
                  </button>
                  {!r.pdfOnly && (
                    <button
                      onClick={() => handleDownloadReport(r.id, "xlsx")}
                      className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-emerald-700 text-white text-xs font-semibold"
                    >
                      <FileSpreadsheet className="w-3.5 h-3.5" /> Excel
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* UNIVERSAL RECORD DELETE: SELECT ANY ONE OR SELECT ALL */}
      {tab === "delete_records" && (() => {
        const filteredDelRecords = delRecords.filter((rec) =>
          (rec.label || "").toLowerCase().includes(delSearch.trim().toLowerCase())
        );
        const allDelChecked =
          filteredDelRecords.length > 0 &&
          filteredDelRecords.every((rec) => selectedDelIds.includes(rec.id));
        return (
          <div className="space-y-5">
            <div className="bg-gradient-to-r from-red-700 to-rose-800 text-white rounded-2xl p-5 shadow-md flex flex-wrap items-center justify-between gap-4 border border-red-900/30">
              <div className="space-y-1 max-w-2xl">
                <h3 className="font-extrabold text-base sm:text-lg flex items-center gap-2">
                  <Trash2 className="w-5 h-5" /> 1-Click Delete EVERYTHING in Portal Dataset
                </h3>
                <p className="text-xs text-red-100 leading-relaxed">
                  Permanently clear ALL stored tuition records at once — <strong>Student details, Marks &amp; Results, Attendance, Latest News &amp; Circulars, Exams, Question Papers, Quizzes, Fees/Payments, Teachers, Staff, Partner Colleges, and Chat logs</strong> (Admin login &amp; portal settings stay safe).
                </p>
              </div>
              <button
                type="button"
                onClick={() => setWipeModalOpen(true)}
                className="px-5 py-3 rounded-xl bg-white text-red-800 hover:bg-red-50 font-black text-xs sm:text-sm shadow-lg inline-flex items-center gap-2 shrink-0"
              >
                <Trash2 className="w-4 h-4" /> Delete ALL Portal Data
              </button>
            </div>
            <div className="bg-white rounded-2xl p-6 shadow-sm border space-y-4">
              <div>
                <h3 className="font-bold text-navy-900 text-lg">Delete Any Data or Students (Select One, Multi-Select, or Select All)</h3>
                <p className="text-xs text-slate-600">
                  Choose any data category below. You can delete a single item using the dropdown or row Delete button, OR check multiple / Select All and delete cleanly in one click.
                </p>
              </div>
              <div className="grid sm:grid-cols-2 gap-4 text-sm">
                <div>
                  <label className="block text-xs font-bold text-slate-600 mb-1">1. Select Data / Record Category</label>
                  <select
                    value={delType}
                    onChange={(e) => {
                      setDelType(e.target.value);
                      setDelSearch("");
                      setSelectedDelIds([]);
                    }}
                    className="w-full rounded-xl border px-3 py-2.5 bg-white font-semibold"
                  >
                    <option value="student">Students &amp; All Student Details (Permanent Delete)</option>
                    <option value="question_paper">Question Papers &amp; Quizzes</option>
                    <option value="examination">Examinations &amp; Marks</option>
                    <option value="mark">Individual Subject Marks</option>
                    <option value="quiz_attempt">Student Quiz Attempts</option>
                    <option value="revaluation">Revaluation / Scanned Copy Requests</option>
                    <option value="certificate">Student Certificates</option>
                    <option value="announcement">Official Circulars &amp; News</option>
                    <option value="payment">Fee Payments &amp; Receipts</option>
                    <option value="salary">Teacher Salary Payouts</option>
                    <option value="teacher">Teachers</option>
                    <option value="staff">Staff Accounts</option>
                    <option value="partner">Partner Colleges / External Tuitions</option>
                    <option value="notification">Notification / SMS / WhatsApp Logs</option>
                    <option value="chat">Teacher-Admin Live Chat Messages</option>
                    <option value="attendance">Student Attendance Records</option>
                    <option value="teacher_attendance">Teacher Attendance Records</option>
                    <option value="subject">Subjects</option>
                    <option value="class">Classes</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-600 mb-1">
                    2. Quick Single-Item Picker ({delLoading ? "Loading..." : `${delRecords.length} found`})
                  </label>
                  <select
                    value={delRecordId}
                    onChange={(e) => setDelRecordId(e.target.value)}
                    className="w-full rounded-xl border px-3 py-2.5 bg-white"
                  >
                    {delRecords.length === 0 ? (
                      <option value="">-- No records in this category --</option>
                    ) : (
                      delRecords.map((rec) => (
                        <option key={rec.id} value={rec.id}>{rec.label}</option>
                      ))
                    )}
                  </select>
                </div>
              </div>
              <div className="flex flex-wrap gap-3 pt-1">
                <button
                  type="button"
                  disabled={!delRecordId || delLoading || bulkDeleting}
                  onClick={async () => {
                    const chosen = delRecords.find((r) => String(r.id) === String(delRecordId));
                    if (!window.confirm(`Permanently delete "${chosen?.label || delRecordId}" from ${delType}?`)) return;
                    try {
                      const res = await api.delete(`/api/admin/records/${delType}/${delRecordId}`);
                      notify(res.data.message);
                      await Promise.all([loadDeleteRecords(delType), loadAll()]);
                    } catch (err) {
                      notify(err.response?.data?.detail || "Could not delete selected record.", "error");
                    }
                  }}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-red-600 hover:bg-red-700 text-white text-xs sm:text-sm font-bold disabled:opacity-50"
                >
                  <Trash2 className="w-4 h-4" /> Delete Single Item Permanently
                </button>
                <button
                  type="button"
                  onClick={() => loadDeleteRecords(delType)}
                  className="px-4 py-2 rounded-xl border text-xs font-bold text-slate-700 hover:bg-slate-50"
                >
                  Refresh List
                </button>
              </div>

              {/* Select All / Multi-Select Checklist Table */}
              <div className="pt-4 border-t space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-3">
                    <label className="inline-flex items-center gap-2 text-xs font-extrabold text-navy-900 cursor-pointer bg-slate-100 px-3 py-2 rounded-xl border">
                      <input
                        type="checkbox"
                        checked={allDelChecked}
                        onChange={(e) => {
                          if (e.target.checked) {
                            setSelectedDelIds(filteredDelRecords.map((r) => r.id));
                          } else {
                            setSelectedDelIds([]);
                          }
                        }}
                      />
                      Select All ({filteredDelRecords.length})
                    </label>
                    <input
                      value={delSearch}
                      onChange={(e) => setDelSearch(e.target.value)}
                      placeholder="Filter items by name, ID, class..."
                      className="rounded-xl border px-3 py-1.5 text-xs min-w-[220px]"
                    />
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      disabled={selectedDelIds.length === 0 || delLoading || bulkDeleting}
                      onClick={async () => {
                        if (
                          !window.confirm(
                            `Permanently DELETE ${selectedDelIds.length} selected item(s) from ${delType}?`
                          )
                        )
                          return;
                        setBulkDeleting(true);
                        try {
                          const res = await api.post("/api/admin/records/bulk-delete", {
                            record_type: delType,
                            ids: selectedDelIds,
                            delete_all: false,
                          });
                          notify(res.data.message);
                          setSelectedDelIds([]);
                          await Promise.all([loadDeleteRecords(delType), loadAll()]);
                        } catch (err) {
                          notify(err.response?.data?.detail || "Bulk deletion failed.", "error");
                        } finally {
                          setBulkDeleting(false);
                        }
                      }}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-red-600 hover:bg-red-700 text-white text-xs font-extrabold disabled:opacity-50"
                    >
                      <Trash2 className="w-3.5 h-3.5" /> Delete Selected ({selectedDelIds.length})
                    </button>
                    <button
                      type="button"
                      disabled={delRecords.length === 0 || delLoading || bulkDeleting}
                      onClick={async () => {
                        if (
                          !window.confirm(
                            `WARNING: Permanently DELETE ALL ${delRecords.length} record(s) in "${delType}"? This cannot be undone.`
                          )
                        )
                          return;
                        setBulkDeleting(true);
                        try {
                          const res = await api.post("/api/admin/records/bulk-delete", {
                            record_type: delType,
                            ids: [],
                            delete_all: true,
                          });
                          notify(res.data.message);
                          setSelectedDelIds([]);
                          await Promise.all([loadDeleteRecords(delType), loadAll()]);
                        } catch (err) {
                          notify(err.response?.data?.detail || "Delete all failed.", "error");
                        } finally {
                          setBulkDeleting(false);
                        }
                      }}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-red-900 hover:bg-black text-white text-xs font-extrabold disabled:opacity-50"
                    >
                      <Trash2 className="w-3.5 h-3.5" /> Delete ALL ({delRecords.length})
                    </button>
                  </div>
                </div>

                <div className="border rounded-xl overflow-hidden max-h-96 overflow-y-auto divide-y">
                  {filteredDelRecords.length === 0 ? (
                    <div className="p-6 text-center text-xs text-slate-400">No matching records found.</div>
                  ) : (
                    filteredDelRecords.map((rec) => {
                      const checked = selectedDelIds.includes(rec.id);
                      return (
                        <div
                          key={rec.id}
                          className={`px-3.5 py-2.5 flex items-center justify-between gap-3 text-xs ${
                            checked ? "bg-red-50/70" : "hover:bg-slate-50"
                          }`}
                        >
                          <label className="flex items-center gap-3 flex-1 min-w-0 cursor-pointer">
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={(e) => {
                                if (e.target.checked) {
                                  setSelectedDelIds((prev) => (prev.includes(rec.id) ? prev : [...prev, rec.id]));
                                } else {
                                  setSelectedDelIds((prev) => prev.filter((x) => x !== rec.id));
                                }
                              }}
                            />
                            <span className="font-medium text-slate-800 truncate">{rec.label}</span>
                          </label>
                          <button
                            type="button"
                            disabled={bulkDeleting}
                            onClick={async () => {
                              if (!window.confirm(`Permanently delete "${rec.label}"?`)) return;
                              try {
                                const res = await api.delete(`/api/admin/records/${delType}/${rec.id}`);
                                notify(res.data.message);
                                await Promise.all([loadDeleteRecords(delType), loadAll()]);
                              } catch (err) {
                                notify(err.response?.data?.detail || "Delete failed.", "error");
                              }
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-red-50 hover:bg-red-100 text-red-700 font-bold shrink-0"
                          >
                            <Trash2 className="w-3.5 h-3.5" /> Delete
                          </button>
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            </div>
          </div>
        );
      })()}

      {/* SETTINGS & AUDIT LOGS */}
      {tab === "settings" && settings && (
        <div className="space-y-6">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              await api.put("/api/admin/settings", settings);
              notify("Institution & gateway settings saved.");
              loadAll();
            }}
            className="bg-white rounded-2xl p-6 shadow-sm border space-y-4"
          >
            <h3 className="font-bold text-navy-900 text-lg">Institution &amp; Signature Settings</h3>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 text-sm">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Tuition Name</label>
                <input value={settings.tuition_name} onChange={(e) => setSettings({ ...settings, tuition_name: e.target.value })} className="w-full rounded-lg border px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Director Name</label>
                <input value={settings.director_name} onChange={(e) => setSettings({ ...settings, director_name: e.target.value })} className="w-full rounded-lg border px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Director Designation</label>
                <input value={settings.director_designation} onChange={(e) => setSettings({ ...settings, director_designation: e.target.value })} className="w-full rounded-lg border px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Phone</label>
                <input value={settings.phone} onChange={(e) => setSettings({ ...settings, phone: e.target.value })} className="w-full rounded-lg border px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Email</label>
                <input value={settings.email} onChange={(e) => setSettings({ ...settings, email: e.target.value })} className="w-full rounded-lg border px-3 py-2" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Academic Year</label>
                <input value={settings.academic_year_label} onChange={(e) => setSettings({ ...settings, academic_year_label: e.target.value })} className="w-full rounded-lg border px-3 py-2" />
              </div>
              <div className="sm:col-span-2 lg:col-span-3">
                <label className="block text-xs font-semibold text-slate-600 mb-1">Campus Address</label>
                <input value={settings.address} onChange={(e) => setSettings({ ...settings, address: e.target.value })} className="w-full rounded-lg border px-3 py-2" />
              </div>
            </div>

            <div className="grid sm:grid-cols-2 gap-4 pt-3 border-t">
              <div className="p-4 rounded-xl bg-slate-50 border space-y-2">
                <div className="font-bold text-sm text-navy-900">Director Authorized Signature Image</div>
                <p className="text-xs text-slate-500">
                  {settings.director_signature_path ? "Authorized signature image uploaded." : "No signature image uploaded yet (clean placeholder shown on Marks Cards)."}
                </p>
                <input
                  type="file"
                  accept="image/*"
                  onChange={async (e) => {
                    const file = e.target.files?.[0];
                    if (!file) return;
                    const fd = new FormData();
                    fd.append("file", file);
                    await api.post("/api/admin/settings/signature", fd);
                    notify("Director signature uploaded.");
                    loadAll();
                  }}
                  className="text-xs"
                />
              </div>

              <div className="p-4 rounded-xl bg-slate-50 border space-y-2.5 text-xs">
                <div className="font-bold text-sm text-navy-900">Full Automatic Server Gateway &amp; Group Auto-Broadcast</div>
                <p className="text-[11px] text-slate-600">
                  Connect an HTTP Webhook / Cloud API below for true <strong>zero-browser automatic delivery</strong> to registered parent numbers &amp; your Group after every action (attendance, exam, marks, results, announcements).
                </p>
                <div className="flex flex-wrap gap-4">
                  <label className="inline-flex items-center gap-1.5 font-semibold text-navy-900">
                    <input
                      type="checkbox"
                      checked={settings.auto_notify_group_on_events ?? true}
                      onChange={(e) => setSettings({ ...settings, auto_notify_group_on_events: e.target.checked })}
                    />
                    Auto-Send Group Message After Every Portal Action
                  </label>
                  <label className="inline-flex items-center gap-1.5">
                    <input type="checkbox" checked={settings.whatsapp_enabled} onChange={(e) => setSettings({ ...settings, whatsapp_enabled: e.target.checked })} />
                    Enable WhatsApp Gateway
                  </label>
                  <label className="inline-flex items-center gap-1.5">
                    <input type="checkbox" checked={settings.sms_enabled} onChange={(e) => setSettings({ ...settings, sms_enabled: e.target.checked })} />
                    Enable Bulk SMS Gateway
                  </label>
                </div>

                <div className="grid sm:grid-cols-2 gap-2">
                  <input
                    placeholder="WhatsApp Gateway Webhook URL (Ultramsg / GreenAPI / WAHA / Custom)"
                    value={settings.whatsapp_webhook_url || ""}
                    onChange={(e) => setSettings({ ...settings, whatsapp_webhook_url: e.target.value })}
                    className="w-full rounded border px-2.5 py-1.5 bg-white"
                  />
                  <input
                    placeholder="WhatsApp Group ID (e.g. 120363...@g.us for auto group posts)"
                    value={settings.whatsapp_group_id || ""}
                    onChange={(e) => setSettings({ ...settings, whatsapp_group_id: e.target.value })}
                    className="w-full rounded border px-2.5 py-1.5 bg-white"
                  />
                  <input
                    placeholder="WhatsApp Cloud Phone Number ID (Meta Cloud optional)"
                    value={settings.whatsapp_phone_number_id || ""}
                    onChange={(e) => setSettings({ ...settings, whatsapp_phone_number_id: e.target.value })}
                    className="w-full rounded border px-2.5 py-1.5 bg-white"
                  />
                  <input
                    placeholder={settings.has_whatsapp_access_token ? "WhatsApp Cloud Token (configured)" : "WhatsApp Cloud Access Token (Meta Cloud optional)"}
                    onChange={(e) => setSettings({ ...settings, whatsapp_access_token: e.target.value })}
                    className="w-full rounded border px-2.5 py-1.5 bg-white"
                  />
                  <input
                    placeholder="Bulk SMS Gateway Webhook URL (Fast2SMS / Textlocal / Twilio / Custom)"
                    value={settings.sms_webhook_url || ""}
                    onChange={(e) => setSettings({ ...settings, sms_webhook_url: e.target.value })}
                    className="w-full rounded border px-2.5 py-1.5 bg-white"
                  />
                  <input
                    placeholder={settings.has_msg91_auth_key ? "MSG91 Auth Key (configured)" : "MSG91 Auth Key (optional carrier SMS)"}
                    onChange={(e) => setSettings({ ...settings, msg91_auth_key: e.target.value })}
                    className="w-full rounded border px-2.5 py-1.5 bg-white"
                  />
                  <input
                    placeholder={settings.has_telegram_bot_token ? "Telegram Bot Token (configured)" : "Telegram Bot Token (100% free instant group option)"}
                    onChange={(e) => setSettings({ ...settings, telegram_bot_token: e.target.value })}
                    className="w-full rounded border px-2.5 py-1.5 bg-white"
                  />
                  <input
                    placeholder="Telegram Group Chat ID (e.g. -1001234567890)"
                    value={settings.telegram_chat_id || ""}
                    onChange={(e) => setSettings({ ...settings, telegram_chat_id: e.target.value })}
                    className="w-full rounded border px-2.5 py-1.5 bg-white"
                  />
                  <input
                    type="password"
                    autoComplete="off"
                    value={settings.openai_api_key || ""}
                    placeholder={settings.has_openai_api_key ? "OpenAI / ChatGPT / Groq API Key (configured — leave blank to keep)" : "OpenAI ChatGPT (sk-...) or Groq (gsk_...) API Key"}
                    onChange={(e) => setSettings({ ...settings, openai_api_key: e.target.value })}
                    className="w-full rounded border px-2.5 py-1.5 bg-white"
                  />
                  <input
                    value={settings.openai_model || ""}
                    placeholder="AI Model (default: gpt-4o-mini or llama-3.3-70b-versatile)"
                    onChange={(e) => setSettings({ ...settings, openai_model: e.target.value })}
                    className="w-full rounded border px-2.5 py-1.5 bg-white"
                  />
                  <input
                    type="password"
                    autoComplete="off"
                    value={settings.gemini_api_key || ""}
                    placeholder={settings.has_gemini_api_key ? "Google Gemini API Key (configured — leave blank to keep)" : "Google Gemini API Key (AI Question Paper & Bilingual Enquiry Bot)"}
                    onChange={(e) => setSettings({ ...settings, gemini_api_key: e.target.value })}
                    className="sm:col-span-2 w-full rounded border px-2.5 py-1.5 bg-white"
                  />
                  <div className="sm:col-span-2 flex flex-wrap items-center gap-2 text-[11px] text-slate-600">
                    <span className={`px-2 py-0.5 rounded-full font-semibold ${settings.has_openai_api_key ? "bg-emerald-100 text-emerald-800" : "bg-slate-200 text-slate-700"}`}>
                      ChatGPT / Groq Key: {settings.has_openai_api_key ? "Configured" : "Not Set"}
                    </span>
                    <span className={`px-2 py-0.5 rounded-full font-semibold ${settings.has_gemini_api_key ? "bg-emerald-100 text-emerald-800" : "bg-slate-200 text-slate-700"}`}>
                      Gemini Key: {settings.has_gemini_api_key ? "Configured" : "Not Set"}
                    </span>
                    <span>Even without an API key, AKTP AI Bot solves Math &amp; answers General Knowledge live.</span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 pt-1 border-t">
                  <input
                    placeholder="Optional test phone (e.g. 9876543210)"
                    value={testGatewayPhone}
                    onChange={(e) => setTestGatewayPhone(e.target.value)}
                    className="rounded border px-2.5 py-1.5 bg-white flex-1 min-w-[180px]"
                  />
                  <button
                    type="button"
                    onClick={async () => {
                      try {
                        await api.put("/api/admin/settings", settings);
                        const res = await api.post("/api/admin/notifications/test-gateway", { test_phone: testGatewayPhone || null });
                        const g = res.data.group_dispatch;
                        const d = res.data.direct_dispatch;
                        notify(`Gateway saved & tested! Group: ${g.status} (${g.provider})${d ? ` | Direct: ${d.status} (${d.provider})` : ""}`);
                        loadAll();
                      } catch (err) {
                        notify(err.response?.data?.detail || "Gateway test failed.", "error");
                      }
                    }}
                    className="px-3.5 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white font-bold"
                  >
                    Save &amp; Test Gateway Now
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      try {
                        await api.put("/api/admin/settings", settings);
                        const res = await api.post("/api/admin/settings/test-ai");
                        notify(`AI Bot (${res.data.mode}): ${res.data.reply}`, res.data.ok ? "success" : "info");
                        loadAll();
                      } catch (err) {
                        notify(err.response?.data?.detail || "AI Bot test failed.", "error");
                      }
                    }}
                    className="px-3.5 py-1.5 rounded-lg bg-indigo-700 hover:bg-indigo-800 text-white font-bold"
                  >
                    Save &amp; Test AI Bot Key
                  </button>
                </div>
              </div>
            </div>

            <button type="submit" className="px-6 py-2.5 rounded-xl bg-navy-900 text-white text-sm font-bold">Save All Settings</button>
          </form>

          <div className="bg-red-50 border-2 border-red-200 rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1 max-w-2xl">
              <h3 className="font-extrabold text-red-900 text-base flex items-center gap-2">
                <Trash2 className="w-4 h-4 text-red-700" /> Danger Zone: Delete ALL Tuition &amp; Dataset Records
              </h3>
              <p className="text-xs text-red-800">
                Wipes every student, mark, attendance entry, latest news/circular, exam, fee payment, quiz, question paper, teacher, staff, and partner record in one click.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setWipeModalOpen(true)}
              className="px-4 py-2.5 rounded-xl bg-red-700 hover:bg-red-800 text-white font-extrabold text-xs sm:text-sm inline-flex items-center gap-2 shadow"
            >
              <Trash2 className="w-4 h-4" /> Delete ALL Portal Data
            </button>
          </div>

          <div className="bg-white rounded-2xl p-5 shadow-sm border">
            <h3 className="font-bold text-navy-900 mb-3">System Audit Logs</h3>
            <div className="overflow-x-auto max-h-72">
              <table className="w-full text-xs">
                <thead className="bg-slate-100">
                  <tr>
                    <th className="p-2 text-left">Timestamp</th>
                    <th className="p-2 text-left">User</th>
                    <th className="p-2 text-left">Action</th>
                    <th className="p-2 text-left">Entity</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {auditLogs.map((l) => (
                    <tr key={l.id}>
                      <td className="p-2">{l.created_at.slice(0, 19).replace("T", " ")}</td>
                      <td className="p-2 font-semibold">{l.user}</td>
                      <td className="p-2 font-mono">{l.action}</td>
                      <td className="p-2">{l.entity_type} {l.entity_id ? `#${l.entity_id}` : ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ADMIN <-> TEACHER SUPPORT CHAT + ADMIN-ONLY AI CREDENTIALS SHARE DESK */}
      {tab === "chats" && (
        <div className="space-y-5">
          {/* Admin-Only AI Credentials Lookup & Direct Person Share Box */}
          <div className="bg-white rounded-2xl border-2 border-[#081B4B] shadow-sm p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-extrabold text-[#081B4B] text-sm sm:text-base flex items-center gap-2">
                  <KeyRound className="w-4 h-4 text-[#C9A227]" /> Admin-Only Credentials Assistant (Share Student, Teacher, Staff &amp; Partner Logins)
                </h3>
                <p className="text-xs text-slate-600">
                  Private — visible ONLY inside Admin Portal (hidden from public chat). Export &amp; send ALL student/parent/teacher credentials in ONE PDF according to Teacher or Class need, OR search any individual login below.
                </p>
              </div>
            </div>

            {/* Batch Credentials PDF Exporter + 1-Click Send to Teacher Live Chat */}
            <div className="p-4 rounded-xl bg-emerald-50/70 border border-emerald-300 space-y-3 text-xs">
              <div className="font-extrabold text-emerald-950 text-sm">
                Share ALL Credentials in 1 Official PDF (Filtered by Teacher / Class / Role)
              </div>
              <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
                <select
                  value={credPdfFilter.scope}
                  onChange={(e) => setCredPdfFilter({ ...credPdfFilter, scope: e.target.value })}
                  className="rounded-xl border border-slate-300 px-3 py-2 bg-white font-semibold"
                >
                  <option value="students_parents">Students + Parents (Combined)</option>
                  <option value="students_only">Students Only</option>
                  <option value="parents_only">Parents Only</option>
                  <option value="teachers">All Teachers</option>
                  <option value="staff_partners">Staff &amp; Partner Colleges</option>
                  <option value="all">EVERY Account in Portal</option>
                </select>
                <select
                  value={credPdfFilter.class_id}
                  onChange={(e) => setCredPdfFilter({ ...credPdfFilter, class_id: e.target.value })}
                  className="rounded-xl border border-slate-300 px-3 py-2 bg-white"
                >
                  <option value="">All Classes (or Teacher Assigned)</option>
                  {classes.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.section})
                    </option>
                  ))}
                </select>
                <select
                  value={credPdfFilter.teacher_id}
                  onChange={(e) => setCredPdfFilter({ ...credPdfFilter, teacher_id: e.target.value })}
                  className="rounded-xl border border-slate-300 px-3 py-2 bg-white"
                >
                  <option value="">Select Teacher (for Class Scope / Chat Share)</option>
                  {teachers.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.teacher_name} ({t.teacher_code})
                    </option>
                  ))}
                </select>
                <label className="inline-flex items-center gap-2 px-3 py-2 rounded-xl border bg-white font-semibold text-slate-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={Boolean(credPdfFilter.reset_passwords)}
                    onChange={(e) => setCredPdfFilter({ ...credPdfFilter, reset_passwords: e.target.checked })}
                  />
                  Include Fresh Passwords in PDF
                </label>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={credPdfBusy}
                  onClick={() => handleDownloadCredentialsPdf()}
                  className="px-4 py-2 rounded-xl bg-[#081B4B] hover:bg-blue-900 text-white font-bold inline-flex items-center gap-1.5 disabled:opacity-60"
                >
                  <Download className="w-3.5 h-3.5" /> {credPdfBusy ? "Generating PDF..." : "Download All Credentials PDF"}
                </button>
                <button
                  type="button"
                  disabled={credPdfBusy || (!credPdfFilter.teacher_id && !selectedChatTeacher?.teacher_id)}
                  onClick={() => handleShareCredentialsPdfInChat(credPdfFilter.teacher_id || selectedChatTeacher?.teacher_id)}
                  className="px-4 py-2 rounded-xl bg-[#075E54] hover:bg-[#064e46] text-white font-bold inline-flex items-center gap-1.5 disabled:opacity-50"
                >
                  <Send className="w-3.5 h-3.5" />
                  Send Credentials PDF in Live Chat
                  {selectedChatTeacher && !credPdfFilter.teacher_id ? ` (${selectedChatTeacher.teacher_name})` : ""}
                </button>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap gap-1.5 text-[11px] font-bold">
                {[
                  { label: "All Students", q: "all students" },
                  { label: "All Teachers", q: "all teachers" },
                  { label: "All Staff", q: "all staff" },
                  { label: "All Partner Colleges", q: "all partner colleges" },
                ].map((chip) => (
                  <button
                    key={chip.label}
                    type="button"
                    onClick={async () => {
                      setCredQuery(chip.q);
                      setCredLoading(true);
                      try {
                        const r = await api.post("/api/admin/ai-credentials", { query: chip.q });
                        setCredResult(r.data);
                      } catch (e) {
                        notify(e.response?.data?.detail || "Credential lookup failed.", "error");
                      } finally {
                        setCredLoading(false);
                      }
                    }}
                    className="px-2.5 py-1 rounded-lg bg-blue-50 hover:bg-blue-100 text-[#081B4B] border border-blue-200"
                  >
                    {chip.label}
                  </button>
                ))}
              </div>
            </div>

            <form
              onSubmit={async (e) => {
                e.preventDefault();
                setCredLoading(true);
                try {
                  const r = await api.post("/api/admin/ai-credentials", { query: credQuery });
                  setCredResult(r.data);
                } catch (err) {
                  notify(err.response?.data?.detail || "Credential lookup failed.", "error");
                } finally {
                  setCredLoading(false);
                }
              }}
              className="flex flex-wrap gap-2 text-xs"
            >
              <input
                value={credQuery}
                onChange={(e) => setCredQuery(e.target.value)}
                placeholder="Ask Admin Bot: e.g. 'all student credentials', 'teacher1', 'AK001', 'Siddaganga college'..."
                className="flex-1 min-w-[240px] rounded-xl border border-slate-300 px-3.5 py-2 outline-none focus:border-[#081B4B]"
              />
              <button
                type="submit"
                disabled={credLoading}
                className="px-4 py-2 rounded-xl bg-[#081B4B] hover:bg-blue-900 text-white font-bold disabled:opacity-60"
              >
                {credLoading ? "Searching..." : "Find & Share Credentials"}
              </button>
            </form>

            {credResult && (
              <div className="space-y-2 pt-2 border-t">
                <div className="text-xs font-semibold text-emerald-800">{credResult.summary}</div>
                <div className="max-h-72 overflow-y-auto divide-y border rounded-xl">
                  {(credResult.accounts || []).map((acc) => {
                    const issued = issuedCredMap[acc.user_id];
                    const activeShareText = issued ? issued.share_text : acc.share_text;
                    const activeWaUrl = issued ? issued.whatsapp_url : acc.whatsapp_url;
                    return (
                      <div key={acc.user_id} className="p-3 bg-slate-50/70 flex flex-wrap items-center justify-between gap-2 text-xs">
                        <div className="space-y-0.5 min-w-0">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="px-2 py-0.5 rounded bg-[#081B4B] text-white text-[10px] font-bold uppercase">
                              {acc.role}
                            </span>
                            <span className="font-bold text-[#081B4B]">{acc.name}</span>
                            <span className="font-mono text-slate-600">({acc.code})</span>
                          </div>
                          <div className="text-slate-700">
                            Login ID: <strong className="font-mono text-indigo-800">{acc.username}</strong>
                            {acc.phone && <span> • Ph: {acc.phone}</span>}
                            {issued && (
                              <span className="ml-2 px-2 py-0.5 rounded bg-emerald-100 text-emerald-900 font-mono font-bold">
                                Password: {issued.password}
                              </span>
                            )}
                          </div>
                          <div className="text-[11px] text-slate-500 truncate">{acc.login_url}</div>
                        </div>
                        <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                          <button
                            type="button"
                            onClick={async () => {
                              try {
                                const res = await api.post(`/api/admin/accounts/${acc.user_id}/reset-share-credentials`);
                                setIssuedCredMap((prev) => ({ ...prev, [acc.user_id]: res.data }));
                                notify(res.data.message);
                              } catch (err) {
                                notify(err.response?.data?.detail || "Could not generate fresh password.", "error");
                              }
                            }}
                            className="px-2.5 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-700 text-white font-bold"
                          >
                            Reset &amp; Issue Password
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              navigator.clipboard?.writeText(activeShareText);
                              notify(`Copied ${acc.name} login details!`);
                            }}
                            className="px-2.5 py-1.5 rounded-lg bg-white border border-slate-300 text-[#081B4B] font-bold"
                          >
                            Copy Info
                          </button>
                          {selectedChatTeacher && (
                            <button
                              type="button"
                              onClick={() => sendAdminChatReply(activeShareText)}
                              className="px-2.5 py-1.5 rounded-lg bg-[#075E54] hover:bg-[#064e46] text-white font-bold"
                            >
                              Send to Live Chat
                            </button>
                          )}
                          {activeWaUrl && (
                            <a
                              href={activeWaUrl}
                              target="_blank"
                              rel="noreferrer"
                              className="px-2.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-bold"
                            >
                              WhatsApp
                            </a>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          <div className="grid lg:grid-cols-12 gap-4">
          <div className="lg:col-span-4 bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden flex flex-col max-h-[580px]">
            <div className="bg-[#075E54] text-white px-4 py-3 flex items-center justify-between">
              <div className="font-bold text-sm">Faculty Query Threads</div>
              <button
                type="button"
                onClick={async () => {
                  const r = await api.get("/api/admin/chats");
                  setChatThreads(r.data || []);
                  if (selectedChatTeacher) await openTeacherChat(selectedChatTeacher);
                }}
                className="text-[11px] px-2.5 py-1 rounded bg-white/15 hover:bg-white/25 font-semibold"
              >
                Refresh
              </button>
            </div>
            <div className="divide-y overflow-y-auto flex-1">
              {chatThreads.length === 0 ? (
                <div className="p-6 text-center text-xs text-slate-400">No active teachers found.</div>
              ) : (
                chatThreads.map((t) => {
                  const active = selectedChatTeacher?.teacher_id === t.teacher_id;
                  return (
                    <button
                      key={t.teacher_id}
                      type="button"
                      onClick={() => openTeacherChat(t)}
                      className={`w-full text-left px-4 py-3 flex items-center justify-between gap-2 transition ${
                        active ? "bg-[#F0F2F5]" : "hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <div className="w-9 h-9 rounded-full bg-emerald-100 text-[#075E54] font-bold text-xs flex items-center justify-center shrink-0">
                          {(t.teacher_name || "T").slice(0, 2).toUpperCase()}
                        </div>
                        <div className="min-w-0">
                          <div className="font-bold text-xs text-navy-900 truncate">{t.teacher_name}</div>
                          <div className="text-[11px] text-slate-500 truncate">
                            {t.last_message || `${t.teacher_code} • ${t.specialization}`}
                          </div>
                        </div>
                      </div>
                      <div className="text-right shrink-0 space-y-1">
                        {t.last_time_label && <div className="text-[10px] text-slate-400">{t.last_time_label}</div>}
                        {t.unread_count > 0 && (
                          <span className="inline-flex items-center justify-center px-2 py-0.5 rounded-full bg-[#25D366] text-white text-[10px] font-bold">
                            {t.unread_count}
                          </span>
                        )}
                      </div>
                    </button>
                  );
                })
              )}
            </div>
          </div>

          <div className="lg:col-span-8">
            {selectedChatTeacher ? (
              <WhatsAppChatBox
                title={`${selectedChatTeacher.teacher_name} (${selectedChatTeacher.teacher_code})`}
                subtitle={`${selectedChatTeacher.specialization}${selectedChatTeacher.phone ? ` • ${selectedChatTeacher.phone}` : ""}`}
                avatarText={(selectedChatTeacher.teacher_name || "T").slice(0, 2).toUpperCase()}
                messages={selectedChatMessages.map((m) => ({
                  id: m.id,
                  isMine: m.sender_role === "admin",
                  senderName: m.sender_role === "admin" ? "You (Admin)" : m.sender_name,
                  text: m.message,
                  timeLabel: m.time_label,
                  isRead: m.is_read,
                  attachment_kind: m.attachment_kind,
                  attachment_name: m.attachment_name,
                  attachment_mime: m.attachment_mime,
                  has_attachment: m.has_attachment,
                  attachment_url: m.attachment_url,
                  attachment_preview_url: m.attachment_preview_url,
                  quiz_share_code: m.quiz_share_code,
                  quiz_title: m.quiz_title,
                  quiz_url: m.quiz_url,
                  quiz_total_marks: m.quiz_total_marks,
                  quiz_question_count: m.quiz_question_count,
                  quiz_duration_minutes: m.quiz_duration_minutes,
                }))}
                draft={adminChatDraft}
                onDraftChange={setAdminChatDraft}
                onSend={(txt) => sendAdminChatReply(txt)}
                sending={sendingAdminChat}
                onRefresh={() => openTeacherChat(selectedChatTeacher)}
                isLive={true}
                onAttachFile={sendAdminChatFile}
                quizzes={adminPapers}
                onSendQuiz={sendAdminChatQuiz}
                onDownloadAttachment={downloadAdminChatAttachment}
                onCopyQuizLink={(url, title) => {
                  navigator.clipboard?.writeText(url);
                  notify(`Copied Quiz Link for '${title}'!`);
                }}
                quickPrompts={[
                  { label: "Approved", text: "Approved. You may proceed now." },
                  { label: "Will Check & Update", text: "Received your query. Checking and updating shortly." },
                ]}
                placeholder={`Reply, attach file, or add quiz for ${selectedChatTeacher.teacher_name}...`}
                emptyText={`Start a live conversation (messages, files & quizzes) with ${selectedChatTeacher.teacher_name}.`}
                heightClass="h-[580px]"
              />
            ) : (
              <div className="bg-white rounded-2xl border p-12 text-center text-sm text-slate-500">
                Select a teacher from the left panel to view queries &amp; reply.
              </div>
            )}
          </div>
          </div>
        </div>
      )}

      {/* HOW TO USE PORTAL GUIDE */}
      {tab === "guide" && (
        <div className="bg-white rounded-2xl p-6 shadow-sm border space-y-5">
          <div>
            <h3 className="font-bold text-navy-900 text-xl">How to Use AKTP Portal — Complete Administrator Guide</h3>
            <p className="text-xs text-slate-600 mt-1">
              End-to-end guide for managing Students, All-Subjects Marks, Verified Fee Receipts, Automatic Server Gateways, and 15-Day Shareable Results.
            </p>
          </div>
          <div className="grid md:grid-cols-2 gap-4 text-sm">
            {[
              {
                step: "1. Automatic SMS / WhatsApp & Group Setup (Zero Browser Prompt)",
                desc: "Go to Settings -> Full Automatic Server Gateway. Add a WhatsApp Gateway Webhook URL (Ultramsg/GreenAPI/WAHA), optional WhatsApp Group ID, or MSG91/SMS Webhook URL, or a free Telegram Bot + Group Chat ID, then click 'Save & Test Gateway Now'. Every portal event & result declaration then dispatches automatically from the server.",
              },
              {
                step: "2. Teacher Clicks Student Name -> All Subjects Marks",
                desc: "Teachers open All Students and click any student's name to jump into Marks Entry with All Subjects loaded by default (or filter a single subject), type marks, and save or submit for your approval.",
              },
              {
                step: "3. Teacher Fee Collection -> Admin Verification -> PDF + SMS",
                desc: "Teachers enter collected student fees under 'Collect Fees'. Open 'Fee Approvals & Receipts' here, click 'Verify & Approve (PDF + SMS)' to credit the student balance, generate the official PDF receipt, and send the PDF download link via SMS/WhatsApp.",
              },
              {
                step: "4. Publish All Results & 15-Day Public Link",
                desc: "Open 'Result Approvals' and click 'Publish All & Announce Results'. All students appear on https://aktp-portal.netlify.app/results with QR-verified Marks Cards signed by G. Akash, B.E. Public links stay active for 15 days and can be extended anytime via API.",
              },
            ].map((item) => (
              <div key={item.step} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
                <div className="font-bold text-navy-900">{item.step}</div>
                <p className="text-xs text-slate-600 leading-relaxed">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ADD / EDIT STUDENT MODAL */}
      {studentModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl shadow-xl max-w-2xl w-full p-6">
            <div className="flex justify-between items-center mb-4">
              <h3 className="font-bold text-lg text-navy-900">
                {editingStudent ? `Edit Student (${editingStudent.student_code})` : "Register New Student (Auto AK ID)"}
              </h3>
              <button onClick={() => setStudentModal(false)}><X className="w-5 h-5" /></button>
            </div>
            <form onSubmit={handleSaveStudent} className="grid sm:grid-cols-2 gap-3 text-sm">
              <input required placeholder="Student Full Name" value={studentForm.student_name} onChange={(e) => setStudentForm({ ...studentForm, student_name: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input type="date" value={studentForm.date_of_birth} onChange={(e) => setStudentForm({ ...studentForm, date_of_birth: e.target.value })} className="rounded-lg border px-3 py-2" />
              <select value={studentForm.gender} onChange={(e) => setStudentForm({ ...studentForm, gender: e.target.value })} className="rounded-lg border px-3 py-2">
                <option value="Male">Male</option>
                <option value="Female">Female</option>
                <option value="Other">Other</option>
              </select>
              <select required value={studentForm.class_id} onChange={(e) => setStudentForm({ ...studentForm, class_id: e.target.value })} className="rounded-lg border px-3 py-2">
                <option value="">Select Class</option>
                {classes.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.section})</option>)}
              </select>
              <input placeholder="Section" value={studentForm.section} onChange={(e) => setStudentForm({ ...studentForm, section: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Student Phone" value={studentForm.student_phone} onChange={(e) => setStudentForm({ ...studentForm, student_phone: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input required placeholder="Parent Name" value={studentForm.parent_name} onChange={(e) => setStudentForm({ ...studentForm, parent_name: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input required placeholder="Parent Phone" value={studentForm.parent_phone} onChange={(e) => setStudentForm({ ...studentForm, parent_phone: e.target.value })} className="rounded-lg border px-3 py-2" />
              <select value={studentForm.assigned_teacher_id || ""} onChange={(e) => setStudentForm({ ...studentForm, assigned_teacher_id: e.target.value })} className="rounded-lg border px-3 py-2">
                <option value="">Assign Teacher (optional)</option>
                {teachers.map((t) => <option key={t.id} value={t.id}>{t.teacher_name}</option>)}
              </select>
              <input placeholder="Address" value={studentForm.address} onChange={(e) => setStudentForm({ ...studentForm, address: e.target.value })} className="sm:col-span-2 rounded-lg border px-3 py-2" />
              {!editingStudent && (
                <>
                  <input placeholder="Student Password (auto-unique if blank)" value={studentForm.student_password || ""} onChange={(e) => setStudentForm({ ...studentForm, student_password: e.target.value })} className="rounded-lg border px-3 py-2" />
                  <input placeholder="Parent Password (auto-unique if blank)" value={studentForm.parent_password || ""} onChange={(e) => setStudentForm({ ...studentForm, parent_password: e.target.value })} className="rounded-lg border px-3 py-2" />
                </>
              )}
              <div className="sm:col-span-2 flex justify-end gap-2 pt-3">
                <button type="button" onClick={() => setStudentModal(false)} className="px-4 py-2 rounded-lg border">Cancel</button>
                <button type="submit" className="px-5 py-2 rounded-lg bg-navy-900 text-white font-semibold">
                  {editingStudent ? "Save Changes" : "Create Student"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* STUDENT ACADEMIC HISTORY MODAL */}
      {historyModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl shadow-xl max-w-2xl w-full p-6 space-y-4">
            <div className="flex justify-between items-center">
              <h3 className="font-bold text-lg text-navy-900">
                Academic Profile — {historyModal.student.student_name} ({historyModal.student.student_code})
              </h3>
              <button onClick={() => setHistoryModal(null)}><X className="w-5 h-5" /></button>
            </div>
            <div className="grid grid-cols-3 gap-3 bg-blue-50 p-3 rounded-xl text-xs">
              <div><strong>Attendance:</strong> {historyModal.attendance.percentage}% ({historyModal.attendance.present_days}/{historyModal.attendance.total_working_days})</div>
              <div><strong>Class:</strong> {historyModal.student.class_name}</div>
              <div><strong>Parent:</strong> {historyModal.student.parent_name}</div>
            </div>
            <div>
              <h4 className="font-bold text-xs uppercase text-slate-500 mb-2">Examination Marks</h4>
              <div className="space-y-1 text-xs">
                {historyModal.marks.map((m) => (
                  <div key={m.id} className="flex justify-between p-2 bg-slate-50 rounded">
                    <span>{m.examination} — {m.subject}</span>
                    <span className="font-bold">{m.marks_obtained}/{m.max_marks} ({m.grade}) [{m.status}]</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* GENERATED / RESET LOGIN CREDENTIALS MODAL */}
      {credentialsModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-lg w-full p-6 space-y-4">
            <div className="flex justify-between items-center border-b pb-3">
              <div className="flex items-center gap-2">
                <KeyRound className="w-5 h-5 text-navy-900" />
                <h3 className="font-bold text-navy-900">{credentialsModal.title}</h3>
              </div>
              <button onClick={() => setCredentialsModal(null)}><X className="w-5 h-5" /></button>
            </div>
            <p className="text-xs text-slate-600">
              Share these unique login details securely with the user. Passwords are encrypted in the database and cannot be viewed later once closed.
            </p>
            {credentialsModal.type === "student_parent" ? (
              <div className="space-y-3 text-xs">
                <div className="p-3.5 rounded-xl bg-blue-50 border border-blue-200 space-y-1">
                  <div className="font-bold text-navy-900 uppercase">Student Portal Login</div>
                  <div>Student ID / Username: <strong className="font-mono text-sm">{credentialsModal.data.student_username}</strong></div>
                  <div>Unique Password: <strong className="font-mono text-sm text-emerald-700">{credentialsModal.data.student_password}</strong></div>
                </div>
                <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 space-y-1">
                  <div className="font-bold text-navy-900 uppercase">Parent Portal Login</div>
                  <div>Registered Phone / Username: <strong className="font-mono text-sm">{credentialsModal.data.parent_phone}</strong> (or <strong>{credentialsModal.data.parent_username}</strong>)</div>
                  <div>
                    Unique Password:{" "}
                    <strong className="font-mono text-sm text-emerald-700">
                      {credentialsModal.data.parent_password || "Existing parent account retained"}
                    </strong>
                  </div>
                </div>
              </div>
            ) : (
              <div className="p-3.5 rounded-xl bg-blue-50 border border-blue-200 space-y-1 text-xs">
                <div className="font-bold text-navy-900 uppercase">Teacher Portal Login</div>
                <div>Teacher Code: <strong>{credentialsModal.data.teacher_code}</strong></div>
                <div>Username: <strong className="font-mono text-sm">{credentialsModal.data.username}</strong></div>
                <div>Unique Access Key / Password: <strong className="font-mono text-sm text-emerald-700">{credentialsModal.data.teacher_password}</strong></div>
              </div>
            )}
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => {
                  const d = credentialsModal.data;
                  const text =
                    credentialsModal.type === "student_parent"
                      ? `AK TUITION PORTAL LOGIN\nStudent: ${d.student_name} (${d.student_username})\nStudent Password: ${d.student_password}\nParent Login: ${d.parent_phone} / ${d.parent_username}\nParent Password: ${d.parent_password || "(existing account)"}`
                      : `AK TUITION TEACHER PORTAL\nName: ${d.teacher_name} (${d.teacher_code})\nUsername: ${d.username}\nAccess Key: ${d.teacher_password}`;
                  navigator.clipboard?.writeText(text);
                  notify("Login credentials copied to clipboard.");
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-navy-900 text-white text-xs font-semibold"
              >
                <Copy className="w-3.5 h-3.5" /> Copy Details
              </button>
              <button type="button" onClick={() => setCredentialsModal(null)} className="px-4 py-2 rounded-lg border text-xs font-semibold">
                Done
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ADMIN MANUAL ANSWER SCHEME MODAL */}
      {adminSchemeModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-2xl w-full max-h-[90vh] flex flex-col overflow-hidden">
            <div className="bg-[#081B4B] text-white px-5 py-3.5 flex items-center justify-between">
              <div>
                <h3 className="font-bold text-sm sm:text-base">Admin Manual Answer Scheme Editor — AKQP-{adminSchemeModal.id}</h3>
                <div className="text-[11px] text-amber-300">{adminSchemeModal.title}</div>
              </div>
              <button onClick={() => setAdminSchemeModal(null)}><X className="w-5 h-5" /></button>
            </div>
            <div className="p-5 overflow-y-auto space-y-4 text-xs">
              <div>
                <label className="block font-bold text-navy-900 mb-1">Overall Marking Scheme / Instructions</label>
                <textarea
                  rows={2}
                  value={adminSchemeModal.evaluation_scheme}
                  onChange={(e) => setAdminSchemeModal({ ...adminSchemeModal, evaluation_scheme: e.target.value })}
                  className="w-full rounded-lg border px-3 py-2"
                />
              </div>
              <div className="space-y-3">
                {adminSchemeModal.questions.map((q, idx) => (
                  <div key={q.id || idx} className="p-3 rounded-xl bg-slate-50 border space-y-2">
                    <div className="font-bold text-navy-900">Q{idx + 1}. {q.question_text} ({q.marks}M)</div>
                    <textarea
                      rows={2}
                      placeholder="Model Answer / Expected Key"
                      value={q.correct_answer || ""}
                      onChange={(e) => {
                        const nextQs = [...adminSchemeModal.questions];
                        nextQs[idx] = { ...nextQs[idx], correct_answer: e.target.value };
                        setAdminSchemeModal({ ...adminSchemeModal, questions: nextQs });
                      }}
                      className="w-full rounded-lg border px-3 py-1.5 bg-white"
                    />
                    <input
                      placeholder="Stepwise Marking Points / Explanation"
                      value={q.explanation || ""}
                      onChange={(e) => {
                        const nextQs = [...adminSchemeModal.questions];
                        nextQs[idx] = { ...nextQs[idx], explanation: e.target.value };
                        setAdminSchemeModal({ ...adminSchemeModal, questions: nextQs });
                      }}
                      className="w-full rounded-lg border px-3 py-1.5 bg-white"
                    />
                  </div>
                ))}
              </div>
            </div>
            <div className="px-5 py-3 bg-slate-50 border-t flex justify-end gap-2">
              <button type="button" onClick={() => setAdminSchemeModal(null)} className="px-4 py-2 rounded-lg border text-xs font-semibold">
                Cancel
              </button>
              <button
                type="button"
                disabled={savingAdminScheme}
                onClick={async () => {
                  setSavingAdminScheme(true);
                  try {
                    const res = await api.put(`/api/admin/question-papers/${adminSchemeModal.id}/scheme`, {
                      evaluation_scheme: adminSchemeModal.evaluation_scheme,
                      items: adminSchemeModal.questions.map((q) => ({
                        question_id: q.id,
                        order_index: q.order_index,
                        correct_answer: q.correct_answer,
                        explanation: q.explanation,
                      })),
                    });
                    notify(res.data.message);
                    const savedId = adminSchemeModal.id;
                    setAdminSchemeModal(null);
                    await loadAll();
                    await openAuthorizedPdf(`/api/admin/question-papers/${savedId}/scheme-pdf`, `AK_Answer_Scheme_AKQP_${savedId}.pdf`);
                  } catch (err) {
                    notify(err.response?.data?.detail || "Could not save scheme.", "error");
                  } finally {
                    setSavingAdminScheme(false);
                  }
                }}
                className="px-4 py-2 rounded-lg bg-[#081B4B] text-white text-xs font-bold"
              >
                {savingAdminScheme ? "Saving..." : "Save Manual Scheme & Open PDF"}
              </button>
            </div>
          </div>
        </div>
      )}

      {wipeModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-2xl border-2 border-red-300">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="font-extrabold text-lg text-red-800 flex items-center gap-2">
                  <Trash2 className="w-5 h-5" /> Delete ALL Portal Data?
                </h3>
                <p className="text-xs text-slate-600 mt-1">
                  This permanently erases everything currently stored in the portal dataset and cannot be undone.
                </p>
              </div>
              <button type="button" onClick={() => !wipeBusy && setWipeModalOpen(false)} className="text-slate-400 hover:text-slate-700">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="bg-red-50 border border-red-200 rounded-xl p-3.5 text-xs text-red-900 space-y-1">
              <div className="font-bold">Everything below will be permanently deleted:</div>
              <ul className="list-disc pl-5 space-y-0.5">
                <li>All <strong>Student Details, Enrollments, Certificates &amp; Parent Logins</strong></li>
                <li>All <strong>Marks, Exam Results, Published Banners &amp; Revaluations</strong></li>
                <li>All <strong>Student &amp; Teacher Attendance Logs</strong></li>
                <li>All <strong>Latest News, Announcements &amp; Official Circulars</strong></li>
                <li>All <strong>Question Papers, Quizzes, Fees, Payments, Teachers, Staff, Partners &amp; Chats</strong></li>
              </ul>
              <div className="pt-1 font-semibold text-emerald-800">
                Note: Your Admin login account and Institution Settings (branding / AI keys) remain safe.
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs font-semibold text-slate-700 bg-slate-50 p-3 rounded-xl border cursor-pointer">
              <input
                type="checkbox"
                checked={wipeKeepClasses}
                onChange={(e) => setWipeKeepClasses(e.target.checked)}
              />
              Keep Classes &amp; Subjects structure (LKG–Class 10) so you can add new students immediately
            </label>
            <div className="flex flex-wrap justify-end gap-2 pt-2 border-t">
              <button
                type="button"
                disabled={wipeBusy}
                onClick={() => setWipeModalOpen(false)}
                className="px-4 py-2 rounded-xl border text-xs font-bold text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={wipeBusy}
                onClick={handleWipeAllPortalData}
                className="px-5 py-2.5 rounded-xl bg-red-700 hover:bg-red-800 text-white text-xs sm:text-sm font-black inline-flex items-center gap-2 disabled:opacity-60 shadow"
              >
                <Trash2 className="w-4 h-4" /> {wipeBusy ? "Deleting Everything..." : "Yes, Delete Everything Permanently"}
              </button>
            </div>
          </div>
        </div>
      )}
    </PortalLayout>
  );
}
