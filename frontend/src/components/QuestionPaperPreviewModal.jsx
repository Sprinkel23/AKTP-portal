import React from "react";
import { Copy, Download, X } from "lucide-react";
import QuestionDiagram from "./QuestionDiagram";

const TYPE_LABELS = {
  MCQ: "Section A — Multiple Choice Questions",
  FILL_IN_BLANK: "Section B — Fill in the Blanks",
  MATCH_FOLLOWING: "Section C — Match the Following",
  ONE_MARK: "One-Mark Questions",
  TWO_MARK: "Two-Mark Questions",
  THREE_MARK: "Three-Mark Questions",
  FOUR_MARK: "Four-Mark Questions",
  FIVE_MARK: "Five-Mark Questions",
  SIX_PLUS_MARK: "Six-Mark & Long Answer Questions",
};

const SHORT_CODES = {
  MCQ: "MCQ",
  FILL_IN_BLANK: "FIB",
  MATCH_FOLLOWING: "MATCH",
  ONE_MARK: "1M",
  TWO_MARK: "2M",
  THREE_MARK: "3M",
  FOUR_MARK: "4M",
  FIVE_MARK: "5M",
  SIX_PLUS_MARK: "6M+",
};

export default function QuestionPaperPreviewModal({ paper, onClose, onDownloadPdf, onCopied }) {
  if (!paper) return null;

  const copyStandardText = () => {
    const lines = [
      `AK TUITION — OFFICIAL EXAMINATION SCHEME`,
      `${paper.subject_code || `AKQP-${paper.id}`} | ${paper.class_name} | ${paper.exam_name}`,
      `${paper.subject_name} (${paper.title})`,
      `Time: ${paper.duration_minutes} Mins | Max. Marks: ${paper.total_marks}`,
      ``,
      `Note / Important Instructions:`,
      `1. Answer ALL questions cleanly in strict serial order.`,
      `2. Figures in the right-hand margin (M) indicate full marks.`,
      ...(paper.instructions ? [`3. ${paper.instructions}`] : []),
      ...(paper.evaluation_scheme ? [`4. Evaluation Scheme: ${paper.evaluation_scheme}`] : []),
      ``,
    ];
    (paper.questions || []).forEach((q, idx) => {
      lines.push(`Q.${idx + 1}. ${q.question_text} [${q.marks} Marks]`);
      (q.options || []).forEach((opt) => lines.push(`   (${opt.option_label}) ${opt.option_text}`));
      (q.match_pairs || []).forEach((mp) => lines.push(`   ${mp.left}  <--->  ${mp.right}`));
    });
    navigator.clipboard?.writeText(lines.join("\n"));
    if (onCopied) onCopied("Formatted Question Paper text copied cleanly!");
  };

  let lastType = null;

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/70 flex items-center justify-center p-4 overflow-y-auto">
      <div className="bg-white rounded-2xl shadow-2xl max-w-4xl w-full max-h-[92vh] flex flex-col border border-slate-300">
        <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-3.5 bg-[#0A2463] text-white rounded-t-2xl">
          <div>
            <div className="font-bold text-sm">Standard Selectable Question Paper Preview (AKQP-{paper.id})</div>
            <div className="text-[11px] text-blue-200">You can highlight, select, and copy any question text directly below.</div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={copyStandardText}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#D4AF37] text-[#0A2463] text-xs font-bold"
            >
              <Copy className="w-3.5 h-3.5" /> Copy Standard Text
            </button>
            {onDownloadPdf && (
              <button
                type="button"
                onClick={onDownloadPdf}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-bold"
              >
                <Download className="w-3.5 h-3.5" /> Download Watermarked PDF
              </button>
            )}
            <button type="button" onClick={onClose} className="p-1.5 rounded-lg bg-white/10 hover:bg-white/20">
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        <div className="p-6 sm:p-8 overflow-y-auto select-text font-serif text-slate-900 bg-white space-y-4">
          <div className="text-center font-bold text-sm tracking-widest uppercase text-[#0A2463]">
            AK TUITION — OFFICIAL EXAMINATION SCHEME
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-xs font-bold">
              <span>Reg. No.</span>
              <div className="inline-flex border border-slate-800">
                {Array.from({ length: 8 }).map((_, i) => (
                  <span key={i} className="w-5 h-6 border-r last:border-r-0 border-slate-800 inline-block" />
                ))}
              </div>
            </div>
            <div className="text-right font-sans">
              <div className="text-sm font-extrabold text-slate-900">{paper.subject_code || `AKQP-${paper.id}`}</div>
              <div className="text-[11px] text-slate-500">Ref: AKQP-{paper.id}</div>
            </div>
          </div>

          <div className="text-center space-y-0.5">
            <div className="font-bold text-base">{paper.class_name} — {paper.exam_name}</div>
            <div className="font-bold text-lg text-[#0A2463]">{paper.subject_name} ({paper.title})</div>
          </div>

          <div className="flex flex-wrap justify-between border-y border-slate-700 py-1.5 text-xs font-semibold">
            <span>Time: {paper.duration_minutes} Mins</span>
            <span>Submitted: {paper.submitted_at_label}</span>
            <span>Max. Marks: {paper.total_marks}</span>
          </div>

          <div className="bg-slate-50 border border-slate-400 p-3 text-xs italic space-y-1 leading-relaxed">
            <div className="font-bold not-italic">Note / Important Instructions:</div>
            <div>1. Answer ALL questions cleanly in strict serial order. Write your AK Register No. in the top boxes.</div>
            <div>2. All figures in the right-hand margin (M) indicate full marks.</div>
            <div>3. Draw neat labelled diagrams and show complete steps where applicable.</div>
            {paper.instructions && <div>4. {paper.instructions}</div>}
            {paper.evaluation_scheme && <div>5. Evaluation Scheme: {paper.evaluation_scheme}</div>}
          </div>

          <table className="w-full border-collapse border border-slate-800 text-xs">
            <thead className="bg-blue-50">
              <tr>
                <th className="border border-slate-800 p-2 w-14 text-center">Q.No</th>
                <th className="border border-slate-800 p-2 w-16 text-center">Type</th>
                <th className="border border-slate-800 p-2 text-left">Questions</th>
                <th className="border border-slate-800 p-2 w-14 text-center">M</th>
              </tr>
            </thead>
            <tbody>
              {(paper.questions || []).length === 0 && paper.has_uploaded_pdf && (
                <tr>
                  <td colSpan={4} className="border border-slate-800 p-6 text-center space-y-3 bg-amber-50/60">
                    <div className="font-sans font-bold text-sm text-[#081B4B]">
                      This is an Uploaded Question Paper PDF ({paper.uploaded_pdf_name || `AKQP-${paper.id}.pdf`}).
                    </div>
                    <p className="font-sans text-xs text-slate-600">
                      Click the button below to view or download the exact uploaded PDF document.
                    </p>
                    {onDownloadPdf && (
                      <button
                        type="button"
                        onClick={onDownloadPdf}
                        className="font-sans inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-extrabold shadow"
                      >
                        <Download className="w-4 h-4" /> Open / Download Uploaded PDF
                      </button>
                    )}
                  </td>
                </tr>
              )}
              {(paper.questions || []).map((q, idx) => {
                const showSec = q.question_type !== lastType;
                lastType = q.question_type;
                return (
                  <React.Fragment key={q.id || idx}>
                    {showSec && (
                      <tr className="bg-slate-100">
                        <td colSpan={4} className="border border-slate-800 p-1.5 text-center font-bold text-[#0A2463]">
                          {TYPE_LABELS[q.question_type] || q.question_type}
                        </td>
                      </tr>
                    )}
                    <tr>
                      <td className="border border-slate-800 p-2 text-center font-bold align-top">Q.{idx + 1}</td>
                      <td className="border border-slate-800 p-2 text-center font-sans text-[11px] font-bold text-slate-600 align-top">
                        {SHORT_CODES[q.question_type] || q.question_type}
                      </td>
                      <td className="border border-slate-800 p-2 space-y-1.5 align-top leading-relaxed">
                        <div className="text-[13px]">{q.question_text}</div>
                        <QuestionDiagram spec={q.diagram_spec} />
                        {(q.options || []).length > 0 && (
                          <div className="pl-3 space-y-0.5 text-slate-700">
                            {q.options.map((o) => (
                              <div key={o.option_label}><strong>({o.option_label})</strong> {o.option_text}</div>
                            ))}
                          </div>
                        )}
                        {(q.match_pairs || []).length > 0 && (
                          <table className="w-full max-w-md border border-slate-400 text-[11px] mt-1">
                            <thead>
                              <tr className="bg-blue-50">
                                <th className="border border-slate-400 p-1 text-left">Column A</th>
                                <th className="border border-slate-400 p-1 text-left">Column B</th>
                              </tr>
                            </thead>
                            <tbody>
                              {q.match_pairs.map((mp, pi) => (
                                <tr key={pi}>
                                  <td className="border border-slate-400 p-1">{mp.left}</td>
                                  <td className="border border-slate-400 p-1">{mp.right}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        )}
                      </td>
                      <td className="border border-slate-800 p-2 text-center font-bold align-top">{q.marks}</td>
                    </tr>
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
