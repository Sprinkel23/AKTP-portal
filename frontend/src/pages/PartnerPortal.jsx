import React, { useEffect, useState } from "react";
import { Clock, Download, Eye, FileCheck2, KeyRound, LayoutDashboard, ShieldCheck } from "lucide-react";
import PortalLayout from "../components/PortalLayout";
import QuestionPaperPreviewModal from "../components/QuestionPaperPreviewModal";
import api, { openAuthorizedPdf } from "../api/client";

export default function PartnerPortal() {
  const [tab, setTab] = useState("papers");
  const [dash, setDash] = useState(null);
  const [papers, setPapers] = useState([]);
  const [pinMap, setPinMap] = useState({});
  const [previewQp, setPreviewQp] = useState(null);
  const [previewPin, setPreviewPin] = useState("");
  const [toast, setToast] = useState({ type: "", text: "" });

  const notify = (text, type = "success") => {
    setToast({ type, text });
    setTimeout(() => setToast({ type: "", text: "" }), 5500);
  };

  const loadAll = async () => {
    try {
      const [dRes, pRes] = await Promise.all([
        api.get("/api/partner/dashboard"),
        api.get("/api/partner/question-papers"),
      ]);
      setDash(dRes.data);
      setPapers(pRes.data || []);
    } catch (e) {
      notify(e.response?.data?.detail || "Unable to load partner college portal data.", "error");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const navItems = [
    { id: "papers", label: "Dispatched Question Papers", icon: ShieldCheck, badge: papers.length },
    { id: "overview", label: "College Overview", icon: LayoutDashboard },
  ];

  const handleDownloadPdf = async (p) => {
    const pin = (pinMap[p.dispatch_id] || "").trim();
    if (!pin) {
      notify("Enter the Secure PIN issued by AK Tuition Admin to download this paper.", "error");
      return;
    }
    try {
      await openAuthorizedPdf(
        `/api/partner/question-papers/${p.dispatch_id}/pdf?pin=${encodeURIComponent(pin)}`,
        `AKQP_${p.paper_id}_${(p.college_name || "PARTNER").replace(/\s+/g, "_")}.pdf`
      );
      notify("Question Paper unlocked & downloaded with Sent/Download timestamp watermark!");
      await loadAll();
    } catch (e) {
      notify(e.parsedMessage || e.response?.data?.detail || "Invalid Secure PIN or download failed.", "error");
    }
  };

  const handlePreview = async (p) => {
    const pin = (pinMap[p.dispatch_id] || "").trim();
    if (!pin) {
      notify("Enter the Secure PIN issued by AK Tuition Admin first.", "error");
      return;
    }
    try {
      const res = await api.post(`/api/partner/question-papers/${p.dispatch_id}/preview`, { pin });
      setPreviewQp(res.data);
      setPreviewPin(pin);
    } catch (e) {
      notify(e.response?.data?.detail || "Invalid Secure PIN.", "error");
    }
  };

  return (
    <PortalLayout
      title="Partner College / Tuition Portal"
      subtitle={dash ? `${dash.college_name} (${dash.partner_code})` : "Authorized External Examination Center"}
      navItems={navItems}
      activeTab={tab}
      onSelectTab={setTab}
    >
      {toast.text && (
        <div
          className={`mb-4 px-4 py-3 rounded-xl text-sm font-semibold border ${
            toast.type === "error"
              ? "bg-red-50 text-red-700 border-red-200"
              : "bg-emerald-50 text-emerald-800 border-emerald-200"
          }`}
        >
          {toast.text}
        </div>
      )}

      {tab === "overview" && dash && (
        <div className="grid sm:grid-cols-3 gap-4">
          <div className="bg-white rounded-2xl p-5 border shadow-sm">
            <div className="text-xs font-semibold text-slate-500 uppercase">Registered College / Tuition</div>
            <div className="text-lg font-extrabold text-[#081B4B] mt-1">{dash.college_name}</div>
            <div className="text-xs font-mono text-slate-500 mt-1">{dash.partner_code} • @{dash.username}</div>
          </div>
          <div className="bg-white rounded-2xl p-5 border shadow-sm">
            <div className="text-xs font-semibold text-slate-500 uppercase">Papers Sent From AK Tuition</div>
            <div className="text-2xl font-extrabold text-[#081B4B] mt-1">{dash.total_dispatched}</div>
          </div>
          <div className="bg-white rounded-2xl p-5 border shadow-sm">
            <div className="text-xs font-semibold text-slate-500 uppercase">Downloaded Papers</div>
            <div className="text-2xl font-extrabold text-emerald-700 mt-1">{dash.downloaded_count}</div>
          </div>
        </div>
      )}

      {tab === "papers" && (
        <div className="space-y-4">
          <div className="bg-blue-50 border border-blue-200 rounded-2xl p-4 text-xs text-[#081B4B] flex items-start gap-3">
            <ShieldCheck className="w-5 h-5 text-[#C9A227] shrink-0 mt-0.5" />
            <div>
              <div className="font-bold text-sm">Authorized Partner College Question Paper Download</div>
              <p className="mt-0.5 text-slate-700">
                Enter the 6-digit <strong>Secure PIN</strong> shared by AK Tuition Administrator to preview or download your question paper PDF. Each downloaded PDF automatically embeds a light transparent watermark registering <strong>AK Tuition Sent Time</strong> and your <strong>Download Time</strong>.
              </p>
            </div>
          </div>

          {papers.length === 0 ? (
            <div className="bg-white rounded-2xl p-10 text-center text-slate-500 border text-sm">
              No question papers have been dispatched to your college / tuition account yet.
            </div>
          ) : (
            <div className="grid md:grid-cols-2 gap-4">
              {papers.map((p) => (
                <div key={p.dispatch_id} className="bg-white rounded-2xl p-5 shadow-sm border space-y-3 flex flex-col justify-between">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[11px] font-mono font-bold px-2.5 py-0.5 rounded bg-blue-50 text-[#081B4B] border border-blue-200">
                          {p.paper_code}
                        </span>
                        {p.qpds_unlock_at_label && (
                          <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full uppercase ${p.qpds_is_sealed ? "bg-red-100 text-red-800" : "bg-emerald-100 text-emerald-800"}`}>
                            {p.qpds_is_sealed ? `QPDS SEALED UNTIL ${p.qpds_unlock_at_label}` : "QPDS UNLOCKED"}
                          </span>
                        )}
                        {p.expires_at_label && (
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 uppercase">
                            2-Hr Auto-Disappears: {p.expires_at_label}
                          </span>
                        )}
                      </div>
                      <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-700 bg-indigo-50 px-2.5 py-0.5 rounded-full">
                        <Clock className="w-3 h-3" /> Sent: {p.sent_at_label}
                      </span>
                    </div>
                    <h4 className="font-bold text-[#081B4B] text-base">{p.title}</h4>
                    <div className="text-xs text-slate-600">
                      {p.class_name} • {p.subject_name} • {p.question_count} Questions • {p.total_marks} Marks ({p.duration_minutes} mins)
                    </div>
                    {p.downloaded_at_label ? (
                      <div className="p-2.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-center gap-2 font-semibold">
                        <FileCheck2 className="w-4 h-4 shrink-0" />
                        <span>
                          Registered Download Time: {p.downloaded_at_label} ({p.download_count}x)
                        </span>
                      </div>
                    ) : (
                      <div className="text-[11px] text-amber-700 font-semibold">
                        Ready for download — download timestamp will be watermarked &amp; registered automatically.
                      </div>
                    )}
                  </div>

                  <div className="pt-2 border-t space-y-2.5">
                    <div className="flex items-center gap-2">
                      <KeyRound className="w-4 h-4 text-slate-400 shrink-0" />
                      <input
                        placeholder="Enter 6-Digit Secure PIN"
                        value={pinMap[p.dispatch_id] || ""}
                        onChange={(e) => setPinMap({ ...pinMap, [p.dispatch_id]: e.target.value })}
                        className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono tracking-widest outline-none focus:border-[#081B4B]"
                      />
                    </div>
                    <div className="grid sm:grid-cols-3 gap-2">
                      <button
                        type="button"
                        onClick={() => handlePreview(p)}
                        className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-[#081B4B] text-[#081B4B] hover:bg-blue-50 text-xs font-bold"
                      >
                        <Eye className="w-4 h-4" /> Preview
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDownloadPdf(p)}
                        className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-[#081B4B] hover:bg-blue-900 text-white text-xs font-bold shadow-sm"
                      >
                        <Download className="w-4 h-4" /> Download QP PDF
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          const pin = (pinMap[p.dispatch_id] || "").trim();
                          if (!pin) {
                            notify("Enter the Secure PIN issued by AK Tuition Admin first.", "error");
                            return;
                          }
                          try {
                            await openAuthorizedPdf(
                              `/api/partner/question-papers/${p.dispatch_id}/scheme-pdf?pin=${encodeURIComponent(pin)}`,
                              `AK_SCHEME_${p.paper_id}_${p.college_name.replace(/[^a-z0-9]/gi, "_")}.pdf`
                            );
                            notify(`Answer Sheet for ${p.paper_code} opened cleanly!`);
                          } catch (e) {
                            notify(e.parsedMessage || e.response?.data?.detail || "Invalid Secure PIN or 2-hour window expired.", "error");
                            loadAll();
                          }
                        }}
                        className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-bold shadow-sm"
                      >
                        <Download className="w-4 h-4" /> Answer Sheet PDF
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}

          <QuestionPaperPreviewModal
            paper={previewQp}
            onClose={() => {
              setPreviewQp(null);
              setPreviewPin("");
            }}
            onCopied={(m) => notify(m)}
            onDownloadPdf={async () => {
              if (!previewQp) return;
              await openAuthorizedPdf(
                `/api/partner/question-papers/${previewQp.dispatch_id}/pdf?pin=${encodeURIComponent(previewPin)}`,
                `AKQP_${previewQp.paper_id}_PARTNER.pdf`
              );
              await loadAll();
            }}
          />
        </div>
      )}
    </PortalLayout>
  );
}
