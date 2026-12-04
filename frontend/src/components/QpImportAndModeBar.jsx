import React, { useState } from "react";
import { CheckCircle2, FileText, Sparkles, Upload, X } from "lucide-react";
import api from "../api/client";

export default function QpImportAndModeBar({
  creationMode,
  setCreationMode,
  qpForm,
  setQpForm,
  parseEndpoint,
  notify,
  isTeacher = false,
}) {
  const [rawQpText, setRawQpText] = useState("");
  const [parsingText, setParsingText] = useState(false);

  const modes = [
    { id: "manual", label: "1. Manual Create / Edit", hint: "Type questions & marks" },
    { id: "auto", label: "2. Automatic Create (Topic AI)", hint: "Generate from topic/type" },
    { id: "pdf", label: "3. Upload PDF or Image Paper", hint: "PDF/Image + Auto Watermark -> Admin" },
    { id: "text", label: "4. Paste QP Text (Auto Template)", hint: "Paste text -> AK Tuition PDF" },
  ];

  const handleFilePick = (file) => {
    if (!file) return;
    const lowerName = (file.name || "").toLowerCase();
    const mime = (file.type || "").toLowerCase();
    const isPdf = mime.includes("pdf") || lowerName.endsWith(".pdf");
    const isImage = mime.startsWith("image/") || /\.(png|jpe?g|webp|gif)$/.test(lowerName);
    if (!isPdf && !isImage) {
      notify("Please select a valid PDF (.pdf) or Image (.png, .jpg, .jpeg, .webp) question paper file.", "error");
      return;
    }
    if (file.size > 8 * 1024 * 1024) {
      notify("Uploaded file must be under 8 MB.", "error");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const baseTitle = file.name.replace(/\.(pdf|png|jpe?g|webp|gif)$/i, "").replace(/[_-]+/g, " ").trim();
      setQpForm((prev) => ({
        ...prev,
        title: (prev.title || "").trim() ? prev.title : baseTitle,
        source_mode: isImage ? "IMAGE_UPLOAD" : "PDF_UPLOAD",
        uploaded_pdf_name: file.name,
        uploaded_pdf_data: String(reader.result || ""),
        is_online_test: false,
        questions: [],
      }));
      notify(
        `Attached ${isImage ? "Image" : "PDF"} "${file.name}". Your custom watermark, Sent Time & Download Time will be stamped automatically on download!`
      );
    };
    reader.readAsDataURL(file);
  };

  const handleParseText = async () => {
    if (rawQpText.trim().length < 5) {
      notify("Paste your question paper text first.", "error");
      return;
    }
    setParsingText(true);
    try {
      const res = await api.post(parseEndpoint, {
        raw_text: rawQpText.trim(),
        class_id: qpForm.class_id ? Number(qpForm.class_id) : null,
        subject_id: qpForm.subject_id ? Number(qpForm.subject_id) : null,
        title: (qpForm.title || "").trim() || null,
        duration_minutes: Number(qpForm.duration_minutes) || 60,
        watermark_text: (qpForm.watermark_text || "").trim() || null,
      });
      const qs = res.data.questions || [];
      if (!qs.length) {
        notify("Could not detect questions in pasted text. Check numbering (e.g. 1. / Q1.).", "error");
        return;
      }
      setQpForm((prev) => ({
        ...prev,
        title: (prev.title || "").trim() ? prev.title : res.data.title || prev.title,
        total_marks: res.data.total_marks || prev.total_marks,
        instructions: res.data.instructions || prev.instructions,
        evaluation_scheme: res.data.evaluation_scheme || prev.evaluation_scheme,
        source_mode: "TEXT_IMPORT",
        uploaded_pdf_name: null,
        uploaded_pdf_data: null,
        questions: qs,
      }));
      notify(`Converted ${qs.length} question(s) (${res.data.total_marks} Marks) into AK Tuition Template! Review below & click Save.`);
      setCreationMode("manual");
    } catch (err) {
      notify(err.response?.data?.detail || "Could not parse question paper text.", "error");
    } finally {
      setParsingText(false);
    }
  };

  return (
    <div className="space-y-3">
      <div className="bg-slate-50 border rounded-xl p-3">
        <div className="text-[11px] font-extrabold uppercase tracking-wide text-slate-600 mb-2">
          Choose Question Paper Creation Option (All 4 Modes Stamp Custom Watermark, Sent Time, Download Time &amp; Fairness QR)
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
          {modes.map((m) => {
            const active = creationMode === m.id;
            return (
              <button
                key={m.id}
                type="button"
                onClick={() => setCreationMode(m.id)}
                className={`text-left px-3 py-2.5 rounded-xl border text-xs transition ${
                  active
                    ? "bg-[#081B4B] text-white border-[#081B4B] shadow-sm"
                    : "bg-white text-slate-800 border-slate-200 hover:bg-blue-50/60"
                }`}
              >
                <div className="font-extrabold">{m.label}</div>
                <div className={`text-[10px] mt-0.5 ${active ? "text-amber-200" : "text-slate-500"}`}>{m.hint}</div>
              </button>
            );
          })}
        </div>
      </div>

      {creationMode === "pdf" && (
        <div className="p-4 rounded-xl bg-amber-50/70 border-2 border-amber-300 space-y-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h4 className="font-extrabold text-navy-900 text-sm flex items-center gap-1.5">
                <Upload className="w-4 h-4 text-amber-700" /> Upload Question Paper PDF or Image → Custom Watermark &amp; Timestamp → Admin / Download Site
              </h4>
              <p className="text-[11px] text-slate-700 mt-0.5">
                {isTeacher
                  ? "Upload any PDF or Image (.pdf, .png, .jpg) to AK Portal. It is automatically watermarked with your custom watermark, Sent Time, Download Time & Fairness stamp before Staff / Affiliated College download."
                  : "Upload any ready-made PDF or Image (.pdf, .png, .jpg) to AK Portal with automatic Custom Watermark, Sent Time & Download Time confidentiality stamps."}
              </p>
            </div>
            {qpForm.uploaded_pdf_data && (
              <button
                type="button"
                onClick={() =>
                  setQpForm((prev) => ({
                    ...prev,
                    source_mode: "MANUAL",
                    uploaded_pdf_name: null,
                    uploaded_pdf_data: null,
                  }))
                }
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white border border-red-300 text-red-700 font-bold"
              >
                <X className="w-3.5 h-3.5" /> Remove File
              </button>
            )}
          </div>
          <label className="flex flex-col items-center justify-center border-2 border-dashed border-amber-400 bg-white rounded-xl p-5 cursor-pointer hover:bg-amber-50/50">
            <FileText className="w-7 h-7 text-amber-700 mb-1" />
            <span className="font-bold text-navy-900 text-xs">
              {qpForm.uploaded_pdf_name ? `Attached File: ${qpForm.uploaded_pdf_name}` : "Click to choose Question Paper PDF or Image (.pdf, .png, .jpg, .webp — max 8 MB)"}
            </span>
            <span className="text-[11px] text-slate-500 mt-0.5">
              Custom Watermark entered above is overlaid across every page alongside Sent Time &amp; Download Time.
            </span>
            <input
              type="file"
              accept="application/pdf,.pdf,image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp"
              onChange={(e) => {
                const picked = e.target.files?.[0];
                e.target.value = "";
                handleFilePick(picked);
              }}
              className="hidden"
            />
          </label>
          {qpForm.uploaded_pdf_data && (
            <div className="space-y-2">
              <div className="flex items-center gap-2 text-emerald-800 bg-emerald-100 border border-emerald-300 rounded-lg px-3 py-2 font-bold">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                Attached ({qpForm.uploaded_pdf_name}). Preview below, enter Custom Watermark above, pick Class &amp; Subject, and click Save!
              </div>
              {String(qpForm.uploaded_pdf_data).startsWith("data:image/") ? (
                <img
                  alt="Uploaded Question Paper Preview"
                  src={qpForm.uploaded_pdf_data}
                  className="max-h-80 mx-auto rounded-xl border border-amber-300 bg-white object-contain"
                />
              ) : (
                <iframe
                  title="Uploaded PDF Preview"
                  src={qpForm.uploaded_pdf_data}
                  className="w-full h-72 rounded-xl border border-amber-300 bg-white"
                />
              )}
            </div>
          )}
        </div>
      )}

      {creationMode === "text" && (
        <div className="p-4 rounded-xl bg-indigo-50/70 border-2 border-indigo-200 space-y-3 text-xs">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h4 className="font-extrabold text-navy-900 text-sm flex items-center gap-1.5">
                <Sparkles className="w-4 h-4 text-indigo-700" /> Paste Question Paper in Text Format → Auto-Create on Official AK Tuition Template
              </h4>
              <p className="text-[11px] text-slate-700 mt-0.5">
                The AK Tuition PDF Template organizes questions neatly into: <strong>Section A (MCQ) → Section B (Fill in the Blanks) → Section C (Match the Following) → 1M / 2M / 3M / 4M / 5M+</strong>. Paste your paper in this clean format below or load the ready sample!
              </p>
            </div>
            <button
              type="button"
              onClick={() =>
                setRawQpText(
                  "Title: Class 10 Science Model Question Paper\n" +
                    "Instructions: All questions are compulsory. Draw neat labeled diagrams wherever necessary.\n\n" +
                    "Section A - Multiple Choice Questions (2 x 1 = 2)\n" +
                    "1. Which gas is released during photosynthesis? A) Nitrogen B) Oxygen C) Carbon dioxide D) Hydrogen\n" +
                    "Ans: B\n" +
                    "2. Which component opposes the flow of electric current? A) Voltmeter B) Resistor C) Battery D) Switch\n" +
                    "Ans: B\n\n" +
                    "Section B - Fill in the Blanks (2 x 1 = 2)\n" +
                    "3. The powerhouse of the cell is ____.\n" +
                    "Ans: Mitochondria\n" +
                    "4. The SI unit of electric current is ____.\n" +
                    "Ans: Ampere\n\n" +
                    "Section C - Match the Following (4 Marks)\n" +
                    "5. Match the following organs with their functions: (4M)\n" +
                    "Heart -> Pumps blood\n" +
                    "Lungs -> Breathing\n" +
                    "Kidney -> Excretion\n" +
                    "Brain -> Control center\n\n" +
                    "Section D - Short & Long Answer Questions\n" +
                    "6. Define electric circuit. (1M)\n" +
                    "7. State Ohm's Law and write its formula V = IR. (2 Marks)\n" +
                    "8. Explain Photosynthesis in green plants with balanced equation and diagram. (5 Marks)"
                )
              }
              className="px-3 py-1.5 rounded-lg bg-white hover:bg-indigo-100 border border-indigo-300 text-indigo-800 font-extrabold shrink-0"
            >
              Load AK Tuition Sample Text
            </button>
          </div>
          <div className="bg-white rounded-xl border border-indigo-200 p-3 text-[11px] text-slate-700 space-y-1">
            <div className="font-bold text-navy-900">Exact Format Rules for Best AK Tuition PDF Output:</div>
            <ul className="list-disc pl-4 space-y-0.5">
              <li>Number every question as <code className="font-mono bg-slate-100 px-1 rounded">1. ...</code> or <code className="font-mono bg-slate-100 px-1 rounded">Q1. ...</code> with marks at end like <code className="font-mono bg-slate-100 px-1 rounded">(1M)</code>, <code className="font-mono bg-slate-100 px-1 rounded">(2 Marks)</code>, or <code className="font-mono bg-slate-100 px-1 rounded">[5M]</code>.</li>
              <li><strong>MCQs:</strong> Put <code className="font-mono bg-slate-100 px-1 rounded">A) ... B) ... C) ... D) ...</code> and optional <code className="font-mono bg-slate-100 px-1 rounded">Ans: B</code> on next line.</li>
              <li><strong>Fill in Blanks:</strong> Include <code className="font-mono bg-slate-100 px-1 rounded">____</code> inside the question line.</li>
              <li><strong>Match the Following:</strong> Write <code className="font-mono bg-slate-100 px-1 rounded">Left -&gt; Right</code> pairs line by line under the match question.</li>
            </ul>
          </div>
          <textarea
            rows={9}
            value={rawQpText}
            onChange={(e) => setRawQpText(e.target.value)}
            placeholder={`Example:\nTitle: Class 10 Science Unit Test\nSection A - MCQ (1 Mark each)\n1. Which gas is released during photosynthesis? A) Nitrogen B) Oxygen C) Carbon dioxide D) Hydrogen\nAns: B\n2. The SI unit of electric current is ____. (1M)\nSection B - Short & Long Questions\n3. State Ohm's Law and write its formula. (2 Marks)\n4. Explain the structure of a plant cell with diagram. (5 Marks)`}
            className="w-full rounded-xl border px-3 py-2.5 bg-white font-mono text-xs"
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-[11px] text-slate-600">
              After converting, you can edit any question/marks or save straight to AK Portal &amp; Send to Admin.
            </span>
            <button
              type="button"
              disabled={parsingText}
              onClick={handleParseText}
              className="px-4 py-2 rounded-xl bg-indigo-700 hover:bg-indigo-800 text-white font-extrabold inline-flex items-center gap-1.5 disabled:opacity-60"
            >
              <Sparkles className="w-3.5 h-3.5" /> {parsingText ? "Converting to AK Template..." : "Auto-Convert Text to AK Tuition Template"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
