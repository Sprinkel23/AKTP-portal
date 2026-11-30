import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { RefreshCw, Download, Printer, FileCheck2, ArrowLeft, Share2, Megaphone } from "lucide-react";
import api, { API_BASE_URL, resolveAssetUrl } from "../api/client";
import { OfficialMarksCardSheet } from "../components/MarksCardModal";

export default function ResultPortalPage() {
  const [params] = useSearchParams();
  const [mode, setMode] = useState("register_no"); // register_no | otp
  const [registerNo, setRegisterNo] = useState(params.get("code") || "");
  const [phone, setPhone] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [otpSent, setOtpSent] = useState(false);

  const [captchaToken, setCaptchaToken] = useState("");
  const [captchaSvg, setCaptchaSvg] = useState("");
  const [captchaAnswer, setCaptchaAnswer] = useState("");

  const [declaredInfo, setDeclaredInfo] = useState({ declared_exams: [], announcements: [] });
  const [availableExams, setAvailableExams] = useState([]);
  const [selectedExamId, setSelectedExamId] = useState(params.get("exam") || "");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [infoMsg, setInfoMsg] = useState("");
  const [loading, setLoading] = useState(false);
  const [revals, setRevals] = useState([]);
  const [revalForm, setRevalForm] = useState({ subject_id: "", request_type: "REVALUATION", expected_marks: "", reason: "" });
  const [revalSending, setRevalSending] = useState(false);
  const [revalFeedback, setRevalFeedback] = useState({ type: "", text: "" });

  const loadCaptcha = async () => {
    try {
      const res = await api.get("/api/public/result-captcha");
      setCaptchaToken(res.data.captcha_token);
      setCaptchaSvg(res.data.svg);
      setCaptchaAnswer("");
    } catch {
      setError("Could not load verification CAPTCHA.");
    }
  };

  useEffect(() => {
    loadCaptcha();
    api
      .get("/api/public/results/announcements")
      .then((res) => setDeclaredInfo(res.data || { declared_exams: [], announcements: [] }))
      .catch(() => {});
  }, []);

  const handleLookup = async (e, overrideExamId = null) => {
    if (e) e.preventDefault();
    setError("");
    setInfoMsg("");
    setLoading(true);
    try {
      const res = await api.post("/api/public/results/lookup", {
        mode,
        register_no: registerNo.trim(),
        phone: phone.trim(),
        otp_code: otpCode.trim(),
        examination_id: overrideExamId || (selectedExamId ? Number(selectedExamId) : null),
        captcha_token: captchaToken,
        captcha_answer: captchaAnswer.trim(),
      });
      setAvailableExams(res.data.available_examinations || []);
      const fetchedResult = res.data.result;
      setResult(fetchedResult);
      setSelectedExamId(String(fetchedResult.examination_id));
      setRevalForm((prev) => ({
        ...prev,
        subject_id: fetchedResult.subjects?.[0]?.subject_id ? String(fetchedResult.subjects[0].subject_id) : "",
      }));
      if (fetchedResult.download_token) {
        api.get(`/api/public/results/revaluations?token=${encodeURIComponent(fetchedResult.download_token)}`)
          .then((r) => setRevals(r.data || []))
          .catch(() => setRevals([]));
      }
      loadCaptcha();
    } catch (err) {
      setError(err.response?.data?.detail || "Unable to fetch examination result. Verify Register No. & CAPTCHA.");
      loadCaptcha();
    } finally {
      setLoading(false);
    }
  };

  const handleSendOtp = async () => {
    setError("");
    setInfoMsg("");
    try {
      const res = await api.post("/api/public/results/request-otp", { phone: phone.trim() });
      setOtpSent(true);
      setInfoMsg(res.data.otp_preview ? `${res.data.message} OTP: ${res.data.otp_preview}` : res.data.message);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not generate OTP.");
    }
  };

  const shareUrl = window.location.origin + "/results" + (registerNo ? `?code=${encodeURIComponent(registerNo)}` : "");

  return (
    <div className="min-h-screen bg-[#f4f7fb] flex flex-col">
      {/* JAMS-Inspired Clean Institutional Header */}
      <header className="bg-white border-b-4 border-[#0A2463] shadow-sm no-print">
        <div className="bg-[#0A2463] text-white text-[11px] font-semibold py-1.5 px-4">
          <div className="max-w-5xl mx-auto flex flex-wrap justify-between items-center gap-2">
            <span>AK TUITION — ACADEMIC &amp; EXAMINATION MANAGEMENT PORTAL</span>
            <span className="text-[#D4AF37]">Director: G. Akash, B.E.</span>
          </div>
        </div>
        <div className="max-w-5xl mx-auto px-4 py-3.5 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <img src="/ak-tuition-logo.png" alt="AK Tuition Logo" className="w-12 h-12 sm:w-14 sm:h-14 object-contain shrink-0" />
            <div>
              <h1 className="font-display font-extrabold text-lg sm:text-2xl text-[#0A2463] tracking-wide">
                AK TUITION — EXAMINATION RESULTS PORTAL
              </h1>
              <p className="text-xs text-slate-600 font-medium">
                Enter Student Register No. (e.g. AK001A) or Registered Mobile OTP + CAPTCHA
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => {
                navigator.clipboard?.writeText(shareUrl);
                setInfoMsg(`Shareable Result Portal link copied: ${shareUrl}`);
              }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[#0A2463] text-[#0A2463] hover:bg-blue-50 text-xs font-bold"
            >
              <Share2 className="w-3.5 h-3.5" /> Copy Shareable Link
            </button>
            <Link
              to="/"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#0A2463] hover:bg-[#1E40AF] text-xs font-bold text-white"
            >
              <ArrowLeft className="w-4 h-4" /> Portal Login
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-5xl w-full mx-auto px-4 py-7 space-y-6">
        {/* Official Declared Results Notice Board */}
        <div className="no-print bg-white rounded-xl border border-slate-200 shadow-sm p-4 space-y-2">
          <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-[#0A2463]">
            <Megaphone className="w-4 h-4 text-[#7C1D24]" />
            <span>Result Declaration Notice Board</span>
          </div>
          {declaredInfo.declared_exams?.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {declaredInfo.declared_exams.map((ex) => (
                <button
                  key={ex.id}
                  type="button"
                  disabled={ex.is_expired}
                  onClick={() => !ex.is_expired && setSelectedExamId(String(ex.id))}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                    ex.is_expired
                      ? "bg-slate-100 text-slate-400 border-slate-200 cursor-not-allowed line-through"
                      : String(selectedExamId) === String(ex.id)
                      ? "bg-[#0A2463] text-white border-[#0A2463]"
                      : "bg-emerald-50 text-emerald-900 border-emerald-200 hover:bg-emerald-100"
                  }`}
                >
                  {ex.is_expired ? "EXPIRED (15d ended):" : "DECLARED:"} {ex.name} ({ex.class_name})
                  {!ex.is_expired && ex.days_remaining != null && (
                    <span className="ml-1.5 opacity-80">• {ex.days_remaining}d left</span>
                  )}
                </button>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-600">
              Examination results will appear automatically once declared by the Administrator.
            </p>
          )}
          {declaredInfo.announcements?.length > 0 && (
            <div className="pt-2 border-t space-y-2">
              <div className="text-[11px] font-bold uppercase tracking-wider text-[#7C1D24]">
                Official Examination / Result Circulars &amp; Press Notices (PDF)
              </div>
              <div className="grid sm:grid-cols-2 gap-2">
                {declaredInfo.announcements.map((a) => (
                  <div key={a.id} className="p-2.5 rounded-lg bg-slate-50 border flex items-start justify-between gap-2 text-xs">
                    <div className="min-w-0">
                      <div className="font-mono text-[10px] font-bold text-[#7C1D24]">
                        {a.reference_number || `CIR-${a.id}`} • {(a.category || "NOTICE").replace(/_/g, " ")}
                      </div>
                      <div className="font-bold text-[#0A2463]">{a.title}</div>
                      <p className="text-[11px] text-slate-600 line-clamp-2 mt-0.5">{a.content}</p>
                    </div>
                    {a.pdf_url && (
                      <a
                        href={resolveAssetUrl(a.pdf_url)}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-[#0A2463] text-white font-bold shrink-0 text-[11px]"
                      >
                        <Download className="w-3.5 h-3.5" /> PDF
                      </a>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Lookup Card */}
        <div className="no-print bg-white rounded-xl shadow-sm border border-slate-200 border-t-4 border-t-[#0A2463] p-6 sm:p-8 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
            <div className="flex items-center gap-2.5">
              <FileCheck2 className="w-6 h-6 text-[#0A2463]" />
              <div>
                <h2 className="text-lg sm:text-xl font-bold text-[#0A2463]">
                  Student Result Lookup
                </h2>
                <p className="text-xs text-slate-500">
                  View and download digitally signed Statement of Marks without logging in.
                </p>
              </div>
            </div>
            <div className="inline-flex rounded-lg border p-1 bg-slate-50 text-xs font-bold">
              <button
                type="button"
                onClick={() => { setMode("register_no"); setError(""); }}
                className={`px-3 py-1.5 rounded-md ${mode === "register_no" ? "bg-[#0A2463] text-white" : "text-slate-600"}`}
              >
                Register No. + Captcha
              </button>
              <button
                type="button"
                onClick={() => { setMode("otp"); setError(""); }}
                className={`px-3 py-1.5 rounded-md ${mode === "otp" ? "bg-[#0A2463] text-white" : "text-slate-600"}`}
              >
                Mobile OTP + Captcha
              </button>
            </div>
          </div>

          {error && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700 font-semibold">{error}</div>}
          {infoMsg && <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-semibold">{infoMsg}</div>}

          <form onSubmit={(e) => handleLookup(e)} className="grid sm:grid-cols-12 gap-4 items-end">
            {mode === "register_no" ? (
              <div className="sm:col-span-5">
                <label className="block text-xs font-bold text-slate-700 mb-1.5 uppercase">
                  Register No. / AK ID *
                </label>
                <input
                  required
                  value={registerNo}
                  onChange={(e) => setRegisterNo(e.target.value)}
                  placeholder="e.g. AK001 or AK001A"
                  className="w-full rounded-lg border-2 border-slate-300 px-3.5 py-2.5 text-sm font-mono uppercase focus:border-[#0A2463] outline-none"
                />
              </div>
            ) : (
              <>
                <div className="sm:col-span-3">
                  <label className="block text-xs font-bold text-slate-700 mb-1.5 uppercase">
                    Registered Mobile *
                  </label>
                  <div className="flex gap-1.5">
                    <input
                      required
                      value={phone}
                      onChange={(e) => setPhone(e.target.value)}
                      placeholder="10-digit number"
                      className="w-full rounded-lg border-2 border-slate-300 px-3 py-2 text-sm focus:border-[#0A2463] outline-none"
                    />
                    <button
                      type="button"
                      onClick={handleSendOtp}
                      className="px-3 py-2 rounded-lg bg-[#0A2463] text-white text-xs font-bold shrink-0"
                    >
                      {otpSent ? "Resend" : "OTP"}
                    </button>
                  </div>
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-bold text-slate-700 mb-1.5 uppercase">Enter OTP *</label>
                  <input
                    required
                    value={otpCode}
                    onChange={(e) => setOtpCode(e.target.value)}
                    placeholder="6-digit OTP"
                    className="w-full rounded-lg border-2 border-slate-300 px-3 py-2 text-sm font-mono focus:border-[#0A2463] outline-none"
                  />
                </div>
              </>
            )}

            <div className="sm:col-span-5 flex flex-wrap items-end gap-2">
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1 uppercase">Captcha Code</label>
                <div className="flex items-center gap-1.5">
                  <div
                    className="border rounded-lg overflow-hidden bg-blue-50"
                    dangerouslySetInnerHTML={{ __html: captchaSvg }}
                  />
                  <button
                    type="button"
                    onClick={loadCaptcha}
                    className="p-2 rounded-lg border bg-slate-50 hover:bg-slate-100 text-slate-700"
                    title="Refresh CAPTCHA"
                  >
                    <RefreshCw className="w-4 h-4" />
                  </button>
                </div>
              </div>
              <div className="flex-1 min-w-[110px]">
                <label className="block text-xs font-bold text-slate-700 mb-1 uppercase">Type Captcha *</label>
                <input
                  required
                  value={captchaAnswer}
                  onChange={(e) => setCaptchaAnswer(e.target.value.toUpperCase())}
                  placeholder="Enter code"
                  className="w-full rounded-lg border-2 border-slate-300 px-3 py-2.5 text-sm font-mono uppercase focus:border-[#0A2463] outline-none"
                />
              </div>
            </div>

            <div className="sm:col-span-2">
              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 px-4 rounded-lg bg-[#0A2463] hover:bg-[#1E40AF] text-white font-bold text-sm shadow transition disabled:opacity-60"
              >
                {loading ? "Checking..." : "SUBMIT"}
              </button>
            </div>
          </form>
        </div>

        {/* Displayed Statement of Marks */}
        {result && (
          <div className="bg-white rounded-xl shadow-lg border p-5 sm:p-8 space-y-4">
            <div className="no-print flex flex-wrap items-center justify-between gap-3 border-b pb-4">
              {availableExams.length > 1 ? (
                <div className="flex items-center gap-2 text-xs">
                  <span className="font-bold text-[#0A2463]">Examination:</span>
                  <select
                    value={selectedExamId}
                    onChange={(e) => setSelectedExamId(e.target.value)}
                    className="rounded-lg border px-3 py-1.5 font-semibold"
                  >
                    {availableExams.map((ex) => (
                      <option key={ex.id} value={ex.id}>{ex.name}</option>
                    ))}
                  </select>
                </div>
              ) : (
                <div className="text-sm font-bold text-emerald-800">
                  Official Statement of Marks — Digitally Signed by {result.director_name}
                  {result.days_remaining != null && (
                    <span className="ml-2 text-xs font-semibold text-slate-500">
                      (Public link valid for {result.days_remaining} more day{result.days_remaining === 1 ? "" : "s"})
                    </span>
                  )}
                </div>
              )}

              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => window.print()}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-300 text-xs font-bold text-slate-700 hover:bg-slate-50"
                >
                  <Printer className="w-4 h-4" /> Print Result
                </button>
                <a
                  href={`${API_BASE_URL}/api/public/results/pdf?token=${encodeURIComponent(result.download_token)}`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#0A2463] text-white text-xs font-bold shadow"
                >
                  <Download className="w-4 h-4 text-[#D4AF37]" /> Download Signed Marks PDF
                </a>
              </div>
            </div>

            <OfficialMarksCardSheet result={result} />

            {/* Raise Marks Re-Entry / Revaluation Request */}
            <div className="no-print border-t pt-6 mt-4 space-y-4">
              <div>
                <h3 className="text-base sm:text-lg font-extrabold text-[#0A2463]">
                  Raise Marks Re-Entry / Revaluation Request
                </h3>
                <p className="text-xs text-slate-600">
                  Noticed a totalling mismatch or want answer-paper revaluation? Submit your request directly to the Controller of Examinations &amp; Staff.
                </p>
              </div>

              {revalFeedback.text && (
                <div className={`p-3 rounded-lg border text-xs font-bold ${revalFeedback.type === "error" ? "bg-red-50 border-red-300 text-red-800" : "bg-emerald-50 border-emerald-300 text-emerald-800"}`}>
                  {revalFeedback.text}
                </div>
              )}

              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  setRevalFeedback({ type: "", text: "" });
                  setRevalSending(true);
                  try {
                    const subjObj = (result.subjects || []).find((s) => String(s.subject_id) === String(revalForm.subject_id));
                    const res = await api.post("/api/public/results/revaluation", {
                      token: result.download_token,
                      subject_id: revalForm.subject_id ? Number(revalForm.subject_id) : null,
                      subject_name: subjObj?.subject || null,
                      request_type: revalForm.request_type,
                      expected_marks: revalForm.expected_marks !== "" ? Number(revalForm.expected_marks) : null,
                      reason: revalForm.reason.trim(),
                    });
                    setRevalFeedback({ type: "success", text: res.data.message });
                    setRevalForm({ ...revalForm, expected_marks: "", reason: "" });
                    const listRes = await api.get(`/api/public/results/revaluations?token=${encodeURIComponent(result.download_token)}`);
                    setRevals(listRes.data || []);
                  } catch (err) {
                    setRevalFeedback({ type: "error", text: err.response?.data?.detail || "Could not submit revaluation request." });
                  } finally {
                    setRevalSending(false);
                  }
                }}
                className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs bg-slate-50 p-4 rounded-xl border"
              >
                <select
                  value={revalForm.subject_id}
                  onChange={(e) => setRevalForm({ ...revalForm, subject_id: e.target.value })}
                  className="rounded-lg border px-3 py-2 bg-white font-semibold"
                >
                  {(result.subjects || []).map((s, i) => (
                    <option key={s.subject_id || i} value={s.subject_id || ""}>
                      {s.subject} ({s.marks_obtained}/{s.max_marks})
                    </option>
                  ))}
                </select>
                <select
                  value={revalForm.request_type}
                  onChange={(e) => setRevalForm({ ...revalForm, request_type: e.target.value })}
                  className="rounded-lg border px-3 py-2 bg-white font-semibold"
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
                  className="rounded-lg border px-3 py-2 bg-white"
                />
                <input
                  required
                  minLength={3}
                  placeholder="Reason / Question number details *"
                  value={revalForm.reason}
                  onChange={(e) => setRevalForm({ ...revalForm, reason: e.target.value })}
                  className="rounded-lg border px-3 py-2 bg-white"
                />
                <button
                  type="submit"
                  disabled={revalSending}
                  className="sm:col-span-2 lg:col-span-4 py-2.5 rounded-lg bg-[#0A2463] hover:bg-[#1E40AF] text-white font-bold disabled:opacity-60"
                >
                  {revalSending ? "Submitting Request..." : "Submit Re-Entry / Revaluation Request"}
                </button>
              </form>

              {revals.length > 0 && (
                <div className="space-y-2">
                  <div className="text-xs font-bold text-[#0A2463]">Submitted Re-Totalling / Revaluation / Scanned Copy Requests</div>
                  <div className="grid sm:grid-cols-2 gap-2.5 text-xs">
                    {revals.map((rv) => (
                      <div key={rv.id} className="p-3 rounded-lg border bg-white flex flex-col justify-between gap-2">
                        <div className="flex justify-between items-start gap-2">
                          <div>
                            <div className="font-bold text-[#0A2463]">{rv.subject_name} • {rv.request_type.replace(/_/g, " ")}</div>
                            <div className="text-slate-600 mt-0.5">Current: {rv.current_marks ?? "-"} | Reason: {rv.reason}</div>
                            {rv.reviewer_remarks && <div className="text-emerald-700 mt-0.5 font-semibold">Reviewer Note: {rv.reviewer_remarks}</div>}
                          </div>
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold shrink-0 ${
                            rv.status === "APPROVED" ? "bg-emerald-100 text-emerald-800" : rv.status === "REJECTED" ? "bg-red-100 text-red-700" : "bg-amber-100 text-amber-800"
                          }`}>
                            {rv.status === "PENDING" ? "COMING SOON • WILL NOTIFY" : `${rv.status}${rv.updated_marks != null ? ` (${rv.updated_marks})` : ""}`}
                          </span>
                        </div>
                        {rv.scanned_copy_path && (
                          <a
                            href={rv.scanned_copy_path}
                            download={`Scanned_Answer_Script_${rv.subject_name}_${rv.id}`}
                            className="inline-flex w-fit items-center gap-1 px-3 py-1 rounded bg-[#0A2463] text-white text-[11px] font-bold"
                          >
                            <Download className="w-3 h-3" /> Download Scanned Answer Script
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
