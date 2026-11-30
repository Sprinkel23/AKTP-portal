import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CheckCircle2, XCircle } from "lucide-react";
import api from "../api/client";
import { OfficialMarksCardSheet } from "../components/MarksCardModal";

export default function VerifyMarksPage() {
  const [params] = useSearchParams();
  const code = params.get("code") || "";
  const exam = params.get("exam") || "";
  const qp = params.get("qp") || "";
  const [data, setData] = useState(null);
  const [qpData, setQpData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (qp) {
      const qs = new URLSearchParams({ qp });
      if (code) qs.set("code", code);
      api
        .get(`/api/public/verify-question-paper?${qs.toString()}`)
        .then((res) => setQpData(res.data))
        .catch((err) => setError(err.response?.data?.detail || "Unable to verify Question Paper."))
        .finally(() => setLoading(false));
      return;
    }
    if (!code) {
      setError("Missing Verification ID in QR verification link.");
      setLoading(false);
      return;
    }
    const qs = new URLSearchParams({ code });
    if (exam) qs.set("exam", exam);
    api
      .get(`/api/public/verify-markscard?${qs.toString()}`)
      .then((res) => setData(res.data))
      .catch((err) => setError(err.response?.data?.detail || "Unable to verify marks card."))
      .finally(() => setLoading(false));
  }, [code, exam, qp]);

  return (
    <div className="min-h-screen bg-[#eef2f7] flex flex-col">
      <header className="bg-[#0A2463] text-white py-4 px-4 shadow border-b-4 border-[#D4AF37]">
        <div className="max-w-4xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <img src="/ak-tuition-logo.png" alt="AK Tuition Logo" className="w-11 h-11 object-contain" />
            <div>
              <div className="font-bold text-lg">AK TUITION</div>
              <div className="text-xs text-blue-200 uppercase tracking-wider">
                {qp ? "QR Question Paper Verification" : "QR Marks Card Verification"}
              </div>
            </div>
          </div>
          <div className="flex gap-3">
            <Link to="/results" className="text-xs font-bold text-[#D4AF37] hover:underline">
              Results Portal
            </Link>
            <Link to="/" className="text-xs font-semibold text-white hover:underline">
              Portal Home
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-4xl w-full mx-auto px-4 py-8">
        {loading ? (
          <div className="bg-white rounded-xl p-8 text-center shadow-sm border text-slate-600">
            Verifying AK Tuition Official Record...
          </div>
        ) : error ? (
          <div className="bg-white rounded-xl p-8 text-center shadow-sm border border-red-200 space-y-3">
            <XCircle className="w-12 h-12 text-red-600 mx-auto" />
            <h2 className="text-xl font-bold text-slate-900">Verification Failed</h2>
            <p className="text-sm text-red-600">{error}</p>
            <Link to="/results" className="inline-block mt-2 px-5 py-2 rounded-lg bg-[#0A2463] text-white text-sm font-semibold">
              Go to Results Portal
            </Link>
          </div>
        ) : qpData ? (
          <div className="space-y-4">
            <div className="flex items-center gap-3 bg-emerald-50 border border-emerald-300 rounded-xl p-4 shadow-sm">
              <CheckCircle2 className="w-7 h-7 text-emerald-600 shrink-0" />
              <div>
                <div className="font-extrabold text-emerald-900 text-sm">QR VERIFIED QUESTION PAPER ({qpData.paper_code})</div>
                <div className="text-xs text-emerald-700">
                  {qpData.tuition_name} • Signature Hash: {qpData.signature_hash}
                </div>
              </div>
            </div>
            <div className="bg-white rounded-xl p-6 shadow-sm border border-slate-200 space-y-3 text-sm">
              <h3 className="text-lg font-bold text-[#0A2463]">{qpData.title}</h3>
              <div className="grid sm:grid-cols-2 gap-3 text-xs bg-slate-50 p-4 rounded-lg border">
                <div>Paper Code: <strong>{qpData.paper_code}</strong></div>
                <div>Examination: <strong>{qpData.exam_name}</strong></div>
                <div>Class / Subject: <strong>{qpData.class_name} — {qpData.subject_name}</strong></div>
                <div>Submitted By: <strong>{qpData.teacher_name}</strong></div>
                <div>Submitted Timestamp: <strong>{qpData.submitted_at_label}</strong></div>
                <div>Duration &amp; Marks: <strong>{qpData.duration_minutes} Mins • {qpData.total_marks} Marks ({qpData.question_count} Questions)</strong></div>
              </div>
              <p className="text-xs text-slate-500">Authorized by {qpData.director_name} • {qpData.tuition_name}</p>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="flex items-center gap-3 bg-emerald-50 border border-emerald-300 rounded-xl p-4 shadow-sm">
              <CheckCircle2 className="w-7 h-7 text-emerald-600 shrink-0" />
              <div>
                <div className="font-extrabold text-emerald-900 text-sm">QR VERIFIED OFFICIAL MARKS CARD</div>
                <div className="text-xs text-emerald-700">
                  {data.tuition_name} • Digitally Verified by {data.director_name}
                </div>
              </div>
            </div>
            <OfficialMarksCardSheet result={data} />
          </div>
        )}
      </main>
    </div>
  );
}
