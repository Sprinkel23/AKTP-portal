import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Award, Copy, Download, FileSpreadsheet, ArrowLeft } from "lucide-react";
import api, { resolveAssetUrl } from "../api/client";

export default function OverallMarksheetPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [examId, setExamId] = useState(searchParams.get("examination_id") || "");
  const [classId, setClassId] = useState(searchParams.get("class_id") || "");
  const [includePending, setIncludePending] = useState(searchParams.get("include_pending") !== "false");
  const [data, setData] = useState({ subject_columns: [], rows: [], exams: [], classes: [], pdf_url: "/api/public/overall-marksheet/pdf" });
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState("");

  const loadData = async (ex = examId, cls = classId, inc = includePending) => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (ex) qs.set("examination_id", ex);
      if (cls) qs.set("class_id", cls);
      qs.set("include_pending", inc ? "true" : "false");
      const res = await api.get(`/api/public/overall-marksheet?${qs.toString()}`);
      setData(res.data || { subject_columns: [], rows: [], exams: [], classes: [], pdf_url: "/api/public/overall-marksheet/pdf" });
    } catch {
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [examId, classId, includePending]);

  const directPdfUrl = resolveAssetUrl(data.pdf_url || "/api/public/overall-marksheet/pdf");
  const pageUrl = `${window.location.origin}/overall-marksheet${
    examId || classId ? `?${new URLSearchParams({ ...(examId ? { examination_id: examId } : {}), ...(classId ? { class_id: classId } : {}), include_pending: String(includePending) }).toString()}` : ""
  }`;

  return (
    <div className="min-h-screen bg-[#EEF2F7] text-slate-900 flex flex-col">
      {/* Official Banner Poster Header */}
      <header className="bg-[#081B4B] text-white border-b-4 border-[#C9A227] px-4 py-5 shadow-md">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <img src="/ak-tuition-logo.png" alt="AK Tuition" className="w-12 h-12 object-contain bg-white rounded-xl p-1" />
            <div>
              <div className="text-[11px] font-bold uppercase tracking-widest text-[#E8C547]">
                Official Examination Gazette • One-Link Poster Mark Sheet
              </div>
              <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight">
                AK TUITION — CONSOLIDATED OVERALL STUDENT MARK SHEET
              </h1>
            </div>
          </div>
          <div className="flex flex-wrap gap-2 text-xs font-bold">
            <a
              href={directPdfUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#C9A227] hover:bg-amber-400 text-[#081B4B] shadow"
            >
              <Download className="w-4 h-4" /> Download Poster Mark Sheet PDF
            </a>
            <button
              type="button"
              onClick={() => {
                navigator.clipboard?.writeText(directPdfUrl);
                setToast("Single Direct PDF Link copied! Anyone can download the Overall Mark Sheet Banner with this link.");
                setTimeout(() => setToast(""), 4000);
              }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white"
            >
              <Copy className="w-4 h-4" /> Copy Direct PDF Link
            </button>
            <a
              href={`https://wa.me/?text=${encodeURIComponent(`AK TUITION OVERALL MARK SHEET POSTER PDF:\n${directPdfUrl}\nLive Web Sheet: ${pageUrl}`)}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-white/15 hover:bg-white/25 text-white"
            >
              WhatsApp Share
            </a>
            <Link to="/" className="inline-flex items-center gap-1 px-3 py-2.5 rounded-xl bg-white/10 hover:bg-white/20">
              <ArrowLeft className="w-3.5 h-3.5" /> Portal Home
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 py-6 space-y-5">
        {toast && (
          <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-300 text-xs font-bold text-emerald-800">
            {toast}
          </div>
        )}

        {/* Filter Controls */}
        <div className="bg-white rounded-2xl p-4 border shadow-sm flex flex-wrap items-center gap-3 text-xs">
          <FileSpreadsheet className="w-4 h-4 text-[#081B4B]" />
          <span className="font-bold text-[#081B4B]">Filter Poster Ledger:</span>
          <select
            value={classId}
            onChange={(e) => {
              const v = e.target.value;
              setClassId(v);
              setSearchParams({ ...(examId ? { examination_id: examId } : {}), ...(v ? { class_id: v } : {}) });
            }}
            className="rounded-lg border px-3 py-2 font-semibold"
          >
            <option value="">All Classes</option>
            {(data.classes || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <select
            value={examId}
            onChange={(e) => {
              const v = e.target.value;
              setExamId(v);
              setSearchParams({ ...(v ? { examination_id: v } : {}), ...(classId ? { class_id: classId } : {}) });
            }}
            className="rounded-lg border px-3 py-2 font-semibold"
          >
            <option value="">All Examinations</option>
            {(data.exams || []).map((ex) => <option key={ex.id} value={ex.id}>{ex.name} ({ex.class_name})</option>)}
          </select>
          <label className="inline-flex items-center gap-1.5 font-semibold text-slate-700 cursor-pointer ml-auto">
            <input
              type="checkbox"
              checked={includePending}
              onChange={(e) => setIncludePending(e.target.checked)}
            />
            Include Pending Staff/Teacher Entries
          </label>
        </div>

        {/* Individual Subject Column Matrix Preview */}
        <div className="bg-white rounded-2xl border-2 border-[#081B4B] shadow-md overflow-hidden">
          <div className="bg-gradient-to-r from-[#081B4B] to-[#1E40AF] text-white px-5 py-3 flex flex-wrap items-center justify-between gap-2 border-b-2 border-[#C9A227]">
            <div className="flex items-center gap-2 font-bold text-sm">
              <Award className="w-4 h-4 text-[#E8C547]" /> Subject-Column Poster Preview ({data.rows.length} Students)
            </div>
            <span className="text-[11px] font-mono text-amber-200">{directPdfUrl}</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-[#081B4B] text-white">
                <tr>
                  <th className="p-2.5 text-center border-r border-white/10">Sl.</th>
                  <th className="p-2.5 text-left border-r border-white/10">Reg. No.</th>
                  <th className="p-2.5 text-left border-r border-white/10">Student Name</th>
                  <th className="p-2.5 text-left border-r border-white/10">Class</th>
                  {(data.subject_columns || []).map((sc) => (
                    <th key={sc.key} className="p-2.5 text-center border-r border-white/10 bg-[#102E7A]">
                      {sc.label}
                    </th>
                  ))}
                  <th className="p-2.5 text-center border-r border-white/10">Total</th>
                  <th className="p-2.5 text-center border-r border-white/10">%</th>
                  <th className="p-2.5 text-center border-r border-white/10">Grade</th>
                  <th className="p-2.5 text-center border-r border-white/10">Rank</th>
                  <th className="p-2.5 text-center">Result</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {loading ? (
                  <tr>
                    <td colSpan={9 + (data.subject_columns?.length || 0)} className="p-8 text-center text-slate-500">
                      Loading consolidated subject marksheet...
                    </td>
                  </tr>
                ) : data.rows.length === 0 ? (
                  <tr>
                    <td colSpan={9 + (data.subject_columns?.length || 0)} className="p-8 text-center text-slate-500">
                      No examination marks entered yet for the selected filters.
                    </td>
                  </tr>
                ) : (
                  data.rows.map((r, idx) => (
                    <tr key={`${r.examination_id}-${r.student_id}`} className={idx % 2 === 1 ? "bg-blue-50/40" : "bg-white"}>
                      <td className="p-2.5 text-center font-semibold">{idx + 1}</td>
                      <td className="p-2.5 font-mono font-bold text-[#081B4B]">{r.student_code}</td>
                      <td className="p-2.5 font-bold text-[#081B4B]">{r.student_name}</td>
                      <td className="p-2.5 text-slate-600">{r.class_name}</td>
                      {(data.subject_columns || []).map((sc) => {
                        const cell = r.subject_marks?.[sc.key];
                        return (
                          <td
                            key={sc.key}
                            className={`p-2.5 text-center font-bold border-x border-slate-100 ${
                              cell?.fail ? "text-red-700 bg-red-50/50" : "text-slate-900"
                            }`}
                          >
                            {cell ? `${cell.obtained}/${cell.max}` : "-"}
                          </td>
                        );
                      })}
                      <td className="p-2.5 text-center font-extrabold text-[#081B4B]">{r.total_obtained}/{r.total_max}</td>
                      <td className="p-2.5 text-center font-bold">{r.percentage}%</td>
                      <td className="p-2.5 text-center font-bold">{r.grade}</td>
                      <td className="p-2.5 text-center font-semibold">{r.rank ? `#${r.rank}` : "-"}</td>
                      <td className={`p-2.5 text-center font-extrabold ${r.result_label === "FAIL" ? "text-red-700" : "text-emerald-700"}`}>
                        {r.result_label}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </main>
    </div>
  );
}
