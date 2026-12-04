import React, { useState } from "react";
import { Plus, Sparkles, Trash2 } from "lucide-react";
import api from "../api/client";
import QuestionDiagram from "./QuestionDiagram";
import QpImportAndModeBar from "./QpImportAndModeBar";

const QUESTION_TYPES = [
  { value: "MCQ", label: "Multiple Choice Question (MCQ)" },
  { value: "FILL_IN_BLANK", label: "Fill in the Blanks" },
  { value: "MATCH_FOLLOWING", label: "Match the Following" },
  { value: "ONE_MARK", label: "One-Mark Question" },
  { value: "TWO_MARK", label: "Two-Mark Question" },
  { value: "THREE_MARK", label: "Three-Mark Question" },
  { value: "FOUR_MARK", label: "Four-Mark Question" },
  { value: "FIVE_MARK", label: "Five-Mark Question" },
  { value: "SIX_PLUS_MARK", label: "Six-Mark & Above Question" },
];

export default function AdminQuestionPaperCreator({ classes = [], subjects = [], exams = [], onCreated, notify }) {
  const [open, setOpen] = useState(false);
  const [autoTopic, setAutoTopic] = useState("");
  const [autoChapters, setAutoChapters] = useState("");
  const [autoSyllabus, setAutoSyllabus] = useState("");
  const [autoDifficulty, setAutoDifficulty] = useState("SCHOOL_STANDARD");
  const [autoChatPrompt, setAutoChatPrompt] = useState("");
  const [aiGenerating, setAiGenerating] = useState(false);
  const [aiGenMode, setAiGenMode] = useState("");
  const [savingQp, setSavingQp] = useState(false);
  const [creationMode, setCreationMode] = useState("manual");
  const [qpBlueprint, setQpBlueprint] = useState({
    mcq_count: 2,
    fill_blank_count: 2,
    match_count: 1,
    match_marks: 4,
    one_mark_count: 2,
    two_mark_count: 2,
    three_mark_count: 2,
    four_mark_count: 1,
    five_mark_count: 1,
  });

  const [qpForm, setQpForm] = useState({
    title: "",
    class_id: "",
    subject_id: "",
    examination_id: "",
    duration_minutes: 60,
    total_marks: 2,
    evaluation_scheme: "Stepwise marking as per AK Tuition rubric.",
    instructions: "Answer all questions neatly.",
    watermark_text: "AK • EXAM",
    is_online_test: true,
    is_published: true,
    auto_evaluate_mcq: true,
    allow_result_view: true,
    quiz_link_enabled: true,
    qpds_auto_send: true,
    qpds_unlock_at: "",
    source_mode: "MANUAL",
    uploaded_pdf_name: null,
    uploaded_pdf_data: null,
    questions: [
      {
        question_type: "MCQ",
        question_text: "",
        marks: 2,
        correct_answer: "A",
        explanation: "",
        diagram_spec: null,
        match_pairs: [{ left: "", right: "" }],
        options: [
          { option_label: "A", option_text: "", is_correct: true },
          { option_label: "B", option_text: "", is_correct: false },
          { option_label: "C", option_text: "", is_correct: false },
          { option_label: "D", option_text: "", is_correct: false },
        ],
      },
    ],
  });

  const blueprintTotalMarks =
    Number(qpBlueprint.mcq_count || 0) * 1 +
    Number(qpBlueprint.fill_blank_count || 0) * 1 +
    Number(qpBlueprint.match_count || 0) * Number(qpBlueprint.match_marks || 4) +
    Number(qpBlueprint.one_mark_count || 0) * 1 +
    Number(qpBlueprint.two_mark_count || 0) * 2 +
    Number(qpBlueprint.three_mark_count || 0) * 3 +
    Number(qpBlueprint.four_mark_count || 0) * 4 +
    Number(qpBlueprint.five_mark_count || 0) * 5;

  const updateBlueprintCount = (field, rawVal) => {
    const val = Math.max(field === "match_marks" ? 1 : 0, parseInt(rawVal || "0", 10) || 0);
    const nextBp = { ...qpBlueprint, [field]: val };
    setQpBlueprint(nextBp);
    const newTotal =
      Number(nextBp.mcq_count || 0) * 1 +
      Number(nextBp.fill_blank_count || 0) * 1 +
      Number(nextBp.match_count || 0) * Number(nextBp.match_marks || 4) +
      Number(nextBp.one_mark_count || 0) * 1 +
      Number(nextBp.two_mark_count || 0) * 2 +
      Number(nextBp.three_mark_count || 0) * 3 +
      Number(nextBp.four_mark_count || 0) * 4 +
      Number(nextBp.five_mark_count || 0) * 5;
    if (newTotal > 0) setQpForm((prev) => ({ ...prev, total_marks: newTotal }));
  };

  const handleAiGenerate = async () => {
    if (!qpForm.class_id || !qpForm.subject_id) {
      notify("Select Class and Subject first before generating the Question Paper.", "error");
      return;
    }
    if (!autoTopic.trim()) {
      notify("Enter Topic or Chapter details for AI Question Paper generation.", "error");
      return;
    }
    if (blueprintTotalMarks <= 0) {
      notify("Select at least 1 question count in the blueprint.", "error");
      return;
    }
    setAiGenerating(true);
    try {
      const res = await api.post("/api/admin/question-papers/ai-generate", {
        title: qpForm.title || null,
        class_id: Number(qpForm.class_id),
        subject_id: Number(qpForm.subject_id),
        examination_id: qpForm.examination_id ? Number(qpForm.examination_id) : null,
        topic: autoTopic.trim(),
        chapters: autoChapters.trim() || null,
        syllabus_text: autoSyllabus.trim() || null,
        duration_minutes: Number(qpForm.duration_minutes) || 60,
        total_marks: blueprintTotalMarks,
        watermark_text: qpForm.watermark_text || null,
        difficulty_level: autoDifficulty,
        chat_prompt: autoChatPrompt.trim() || null,
        mcq_count: Number(qpBlueprint.mcq_count || 0),
        fill_blank_count: Number(qpBlueprint.fill_blank_count || 0),
        match_count: Number(qpBlueprint.match_count || 0),
        match_marks: Number(qpBlueprint.match_marks || 4),
        one_mark_count: Number(qpBlueprint.one_mark_count || 0),
        two_mark_count: Number(qpBlueprint.two_mark_count || 0),
        three_mark_count: Number(qpBlueprint.three_mark_count || 0),
        four_mark_count: Number(qpBlueprint.four_mark_count || 0),
        five_mark_count: Number(qpBlueprint.five_mark_count || 0),
      });
      setAiGenMode(res.data.mode || "");
      setQpForm((prev) => ({
        ...prev,
        title: res.data.title || prev.title,
        total_marks: res.data.total_marks || blueprintTotalMarks,
        instructions: res.data.instructions || prev.instructions,
        evaluation_scheme: res.data.evaluation_scheme || prev.evaluation_scheme,
        watermark_text: res.data.watermark_text || prev.watermark_text,
        source_mode: "AUTO",
        uploaded_pdf_name: null,
        uploaded_pdf_data: null,
        questions: (res.data.questions || []).map((q) => ({
          question_type: q.question_type || "TWO_MARK",
          question_text: q.question_text || "",
          marks: Number(q.marks) || 1,
          correct_answer: q.correct_answer || "",
          explanation: q.explanation || "",
          diagram_spec: q.diagram_spec || null,
          match_pairs: (q.match_pairs || []).length ? q.match_pairs : [{ left: "", right: "" }],
          options: (q.options || []).length
            ? q.options
            : [
                { option_label: "A", option_text: "", is_correct: true },
                { option_label: "B", option_text: "", is_correct: false },
                { option_label: "C", option_text: "", is_correct: false },
                { option_label: "D", option_text: "", is_correct: false },
              ],
        })),
      }));
      notify(`Admin generated ${(res.data.questions || []).length} questions (${res.data.mode}). Review below and click Save & Auto-Approve!`);
      setCreationMode("manual");
    } catch (err) {
      notify(err.response?.data?.detail || "AI generation failed.", "error");
    } finally {
      setAiGenerating(false);
    }
  };

  const handleCreateSubmit = async (e) => {
    e.preventDefault();
    if (!qpForm.class_id || !qpForm.subject_id) {
      notify("Select Class and Subject first.", "error");
      return;
    }
    const validQs = qpForm.questions.filter((q) => (q.question_text || "").trim().length > 0);
    if (!validQs.length && !qpForm.uploaded_pdf_data) {
      notify("Enter at least 1 question, convert text, generate with AI, or upload a Question Paper PDF.", "error");
      return;
    }
    const effectiveQs = creationMode === "pdf" && qpForm.uploaded_pdf_data ? [] : validQs;
    const computedTotal = effectiveQs.reduce((acc, q) => acc + (Number(q.marks) || 0), 0);
    const subjLabel = subjects.find((s) => String(s.id) === String(qpForm.subject_id))?.name || "Subject";
    const cleanTitle = (qpForm.title || "").trim() || `${subjLabel} Question Paper`;

    setSavingQp(true);
    try {
      const res = await api.post("/api/admin/question-papers", {
        ...qpForm,
        title: cleanTitle,
        class_id: Number(qpForm.class_id),
        subject_id: Number(qpForm.subject_id),
        examination_id: qpForm.examination_id ? Number(qpForm.examination_id) : null,
        duration_minutes: Number(qpForm.duration_minutes) || 60,
        total_marks: computedTotal > 0 ? computedTotal : Math.max(1, Number(qpForm.total_marks) || 50),
        watermark_text: (qpForm.watermark_text || "").trim() || "AK • EXAM",
        qpds_unlock_at: qpForm.qpds_unlock_at ? new Date(qpForm.qpds_unlock_at).toISOString() : null,
        source_mode:
          qpForm.uploaded_pdf_data && creationMode === "pdf"
            ? qpForm.source_mode === "IMAGE_UPLOAD"
              ? "IMAGE_UPLOAD"
              : "PDF_UPLOAD"
            : qpForm.source_mode || "MANUAL",
        questions: effectiveQs.map((q, i) => ({
          ...q,
          question_text: q.question_text.trim(),
          marks: Math.max(0.5, Number(q.marks) || 1),
          order_index: i + 1,
          match_pairs:
            q.question_type === "MATCH_FOLLOWING"
              ? (q.match_pairs || []).filter((p) => (p.left || "").trim() || (p.right || "").trim())
              : null,
          options:
            q.question_type === "MCQ"
              ? (q.options || []).map((o) => ({
                  option_label: o.option_label || "A",
                  option_text: (o.option_text || "").trim() || "-",
                  is_correct: Boolean(o.is_correct),
                }))
              : [],
        })),
      });
      notify(
        `Created & Approved AKQP-${res.data.id} (${res.data.title})! Staff PIN: ${res.data.staff_download_pin} | Ready to Send to Staff, Group, or Partner Colleges!`
      );
      setQpForm((prev) => ({
        ...prev,
        title: "",
        source_mode: "MANUAL",
        uploaded_pdf_name: null,
        uploaded_pdf_data: null,
        questions: [
          {
            question_type: "MCQ",
            question_text: "",
            marks: 2,
            correct_answer: "A",
            explanation: "",
            diagram_spec: null,
            match_pairs: [{ left: "", right: "" }],
            options: [
              { option_label: "A", option_text: "", is_correct: true },
              { option_label: "B", option_text: "", is_correct: false },
              { option_label: "C", option_text: "", is_correct: false },
              { option_label: "D", option_text: "", is_correct: false },
            ],
          },
        ],
      }));
      setCreationMode("manual");
      setOpen(false);
      if (onCreated) await onCreated(res.data);
    } catch (err) {
      notify(err.response?.data?.detail || "Could not create Question Paper.", "error");
    } finally {
      setSavingQp(false);
    }
  };

  return (
    <div className="bg-white rounded-2xl border-2 border-[#081B4B] shadow-sm overflow-hidden">
      <div className="bg-gradient-to-r from-[#081B4B] to-[#1E40AF] text-white px-5 py-3.5 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-extrabold text-sm sm:text-base flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-[#E8C547]" /> Admin Direct Question Paper, Diagram &amp; Quiz Creator
          </h3>
          <p className="text-[11px] text-blue-100">
            Create any Question Paper manually or with Gemini AI (including 1st/2nd Std visual diagrams), auto-approve with Staff/Partner PINs, and share Quiz Links!
          </p>
        </div>
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className="px-4 py-2 rounded-xl bg-[#C9A227] hover:bg-amber-400 text-[#081B4B] text-xs font-extrabold"
        >
          {open ? "Close Creator ▲" : "+ Create New Question Paper / Quiz ▼"}
        </button>
      </div>

      {open && (
        <form noValidate onSubmit={handleCreateSubmit} className="p-5 space-y-4">
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <input
              placeholder="Paper Title (optional — auto fills)"
              value={qpForm.title}
              onChange={(e) => setQpForm({ ...qpForm, title: e.target.value })}
              className="rounded-lg border px-3 py-2"
            />
            <select
              required
              value={qpForm.class_id}
              onChange={(e) => setQpForm({ ...qpForm, class_id: e.target.value })}
              className="rounded-lg border px-3 py-2"
            >
              <option value="">Select Class *</option>
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.section})
                </option>
              ))}
            </select>
            <select
              required
              value={qpForm.subject_id}
              onChange={(e) => setQpForm({ ...qpForm, subject_id: e.target.value })}
              className="rounded-lg border px-3 py-2"
            >
              <option value="">Select Subject *</option>
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.code})
                </option>
              ))}
            </select>
            <select
              value={qpForm.examination_id}
              onChange={(e) => setQpForm({ ...qpForm, examination_id: e.target.value })}
              className="rounded-lg border px-3 py-2"
            >
              <option value="">Optional Linked Examination</option>
              {exams.map((ex) => (
                <option key={ex.id} value={ex.id}>
                  {ex.name}
                </option>
              ))}
            </select>
            <input
              type="number"
              required
              placeholder="Duration (mins)"
              value={qpForm.duration_minutes}
              onChange={(e) => setQpForm({ ...qpForm, duration_minutes: e.target.value })}
              className="rounded-lg border px-3 py-2"
            />
            <input
              type="number"
              required
              placeholder="Total Marks"
              value={qpForm.total_marks}
              onChange={(e) => setQpForm({ ...qpForm, total_marks: e.target.value })}
              className="rounded-lg border px-3 py-2"
            />
            <input
              placeholder="Watermark Text (e.g. AK TUITION)"
              value={qpForm.watermark_text}
              onChange={(e) => setQpForm({ ...qpForm, watermark_text: e.target.value })}
              className="rounded-lg border px-3 py-2"
            />
            <input
              placeholder="Instructions"
              value={qpForm.instructions}
              onChange={(e) => setQpForm({ ...qpForm, instructions: e.target.value })}
              className="rounded-lg border px-3 py-2"
            />
            <input
              placeholder="Evaluation Scheme"
              value={qpForm.evaluation_scheme}
              onChange={(e) => setQpForm({ ...qpForm, evaluation_scheme: e.target.value })}
              className="sm:col-span-2 lg:col-span-4 rounded-lg border px-3 py-2"
            />
          </div>

          <div className="flex flex-wrap items-center gap-4 bg-emerald-50 border border-emerald-200 rounded-xl px-4 py-2 text-xs">
            <label className="inline-flex items-center gap-2 font-bold text-[#081B4B] cursor-pointer">
              <input
                type="checkbox"
                checked={Boolean(qpForm.is_online_test)}
                onChange={(e) => setQpForm({ ...qpForm, is_online_test: e.target.checked })}
              />
              Enable Student Portal Online Quiz
            </label>
            <label className="inline-flex items-center gap-2 font-bold text-emerald-800 cursor-pointer">
              <input
                type="checkbox"
                checked={Boolean(qpForm.quiz_link_enabled)}
                onChange={(e) => setQpForm({ ...qpForm, quiz_link_enabled: e.target.checked })}
              />
              Enable Direct Quiz Share Link (/quiz/AKQZ-...)
            </label>
            <div className="flex items-center gap-2 ml-auto">
              <span className="font-bold text-[#081B4B]">QPDS Auto-Unlock Time (blank = Instant):</span>
              <input
                type="datetime-local"
                value={qpForm.qpds_unlock_at || ""}
                onChange={(e) => setQpForm({ ...qpForm, qpds_unlock_at: e.target.value })}
                className="rounded border px-2 py-1 text-xs bg-white"
              />
            </div>
          </div>

          {/* 4-Mode Selector + PDF Upload + Text-to-AK-Template */}
          <QpImportAndModeBar
            creationMode={creationMode}
            setCreationMode={setCreationMode}
            qpForm={qpForm}
            setQpForm={setQpForm}
            parseEndpoint="/api/admin/question-papers/parse-text"
            notify={notify}
          />

          {/* Gemini AI + Chat Prompt + 1st/2nd Std Visual Diagram Generator */}
          {creationMode === "auto" && (
          <div className="p-4 rounded-xl bg-blue-50/70 border border-blue-200 space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-bold text-navy-900 text-sm">Gemini AI &amp; Chat Question Paper Generator</span>
              {aiGenMode && (
                <span className="px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-bold text-[11px]">
                  Generated via: {aiGenMode}
                </span>
              )}
            </div>
            <div className="grid sm:grid-cols-2 gap-2.5">
              <input
                placeholder="Topic (e.g. Shapes & Counting, Calculus)"
                value={autoTopic}
                onChange={(e) => setAutoTopic(e.target.value)}
                className="rounded-lg border px-3 py-2 bg-white"
              />
              <input
                placeholder="Chapters (e.g. Unit 1 & 2)"
                value={autoChapters}
                onChange={(e) => setAutoChapters(e.target.value)}
                className="rounded-lg border px-3 py-2 bg-white"
              />
              <select
                value={autoDifficulty}
                onChange={(e) => setAutoDifficulty(e.target.value)}
                className="rounded-lg border px-3 py-2 bg-white font-semibold text-navy-900"
              >
                <option value="SCHOOL_STANDARD">Exact School Standard Version (Matches Pasted Topic/Notes)</option>
                <option value="NURSERY_LKG_UKG">UKG / LKG / Nursery Picture &amp; Activity-Based Paper</option>
                <option value="PRIMARY_VISUAL">1st / 2nd Std Visual Diagram &amp; Activity Paper</option>
                <option value="BOARD_EXAM">Board Exam Standard Pattern Paper</option>
                <option value="HIGH_LEVEL">High-Level Board / HOTS / Olympiad Paper</option>
              </select>
              <input
                placeholder="Chat Prompt to Gemini (e.g. Add clock & counting diagrams)"
                value={autoChatPrompt}
                onChange={(e) => setAutoChatPrompt(e.target.value)}
                className="rounded-lg border px-3 py-2 bg-white"
              />
            </div>
            <textarea
              rows={2}
              placeholder="Paste Syllabus / Subtopics..."
              value={autoSyllabus}
              onChange={(e) => setAutoSyllabus(e.target.value)}
              className="w-full rounded-lg border px-3 py-2 bg-white"
            />
            <div className="grid grid-cols-3 sm:grid-cols-5 lg:grid-cols-9 gap-2 bg-white p-2.5 rounded-lg border">
              {[
                { key: "mcq_count", label: "MCQ (1M)" },
                { key: "fill_blank_count", label: "FIB (1M)" },
                { key: "match_count", label: `Match (${qpBlueprint.match_marks}M)` },
                { key: "match_marks", label: "M/Match" },
                { key: "one_mark_count", label: "1M Qs" },
                { key: "two_mark_count", label: "2M Qs" },
                { key: "three_mark_count", label: "3M Qs" },
                { key: "four_mark_count", label: "4M Qs" },
                { key: "five_mark_count", label: "5M Qs" },
              ].map((it) => (
                <label key={it.key} className="block bg-slate-50 border rounded p-1.5">
                  <span className="block text-[10px] font-semibold text-slate-600 truncate">{it.label}</span>
                  <input
                    type="number"
                    min={it.key === "match_marks" ? "1" : "0"}
                    max="50"
                    value={qpBlueprint[it.key]}
                    onChange={(e) => updateBlueprintCount(it.key, e.target.value)}
                    className="w-full rounded border px-1.5 py-0.5 text-xs font-bold bg-white"
                  />
                </label>
              ))}
            </div>
            <button
              type="button"
              disabled={aiGenerating}
              onClick={handleAiGenerate}
              className="px-4 py-2 rounded-lg bg-navy-900 hover:bg-blue-900 text-white font-bold disabled:opacity-60"
            >
              {aiGenerating ? "Generating with Gemini..." : `Generate Standard Paper (${blueprintTotalMarks} Marks)`}
            </button>
          </div>
          )}

          {/* Question List Builder (hidden during pure PDF upload) */}
          {creationMode !== "pdf" && (
          <div className="space-y-3">
            {qpForm.questions.map((q, qIdx) => (
              <div key={qIdx} className="p-3.5 rounded-xl bg-slate-50 border space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold text-xs text-navy-900">Question {qIdx + 1}</span>
                  <div className="flex items-center gap-2">
                    <select
                      value={q.question_type}
                      onChange={(e) => {
                        const next = [...qpForm.questions];
                        next[qIdx].question_type = e.target.value;
                        setQpForm({ ...qpForm, questions: next });
                      }}
                      className="rounded border px-2 py-1 text-xs bg-white"
                    >
                      {QUESTION_TYPES.map((qt) => (
                        <option key={qt.value} value={qt.value}>
                          {qt.label}
                        </option>
                      ))}
                    </select>
                    <input
                      type="number"
                      step="0.5"
                      value={q.marks}
                      onChange={(e) => {
                        const next = [...qpForm.questions];
                        next[qIdx].marks = e.target.value;
                        setQpForm({ ...qpForm, questions: next });
                      }}
                      className="w-16 rounded border px-2 py-1 text-xs bg-white"
                      placeholder="Marks"
                    />
                    {qpForm.questions.length > 1 && (
                      <button
                        type="button"
                        onClick={() => setQpForm({ ...qpForm, questions: qpForm.questions.filter((_, i) => i !== qIdx) })}
                        className="p-1 text-red-600"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>
                <textarea
                  required
                  rows={2}
                  placeholder="Enter question text..."
                  value={q.question_text}
                  onChange={(e) => {
                    const next = [...qpForm.questions];
                    next[qIdx].question_text = e.target.value;
                    setQpForm({ ...qpForm, questions: next });
                  }}
                  className="w-full rounded-lg border px-3 py-2 text-xs bg-white"
                />
                {q.question_type === "MCQ" && (
                  <div className="grid sm:grid-cols-2 gap-2">
                    {(q.options || []).map((opt, oIdx) => (
                      <div key={opt.option_label} className="flex items-center gap-2">
                        <input
                          type="radio"
                          name={`admin-corr-${qIdx}`}
                          checked={opt.is_correct}
                          onChange={() => {
                            const next = [...qpForm.questions];
                            next[qIdx].options.forEach((o, i) => (o.is_correct = i === oIdx));
                            next[qIdx].correct_answer = opt.option_label;
                            setQpForm({ ...qpForm, questions: next });
                          }}
                        />
                        <input
                          required
                          placeholder={`Option ${opt.option_label}`}
                          value={opt.option_text}
                          onChange={(e) => {
                            const next = [...qpForm.questions];
                            next[qIdx].options[oIdx].option_text = e.target.value;
                            setQpForm({ ...qpForm, questions: next });
                          }}
                          className="flex-1 rounded border px-2.5 py-1 text-xs bg-white"
                        />
                      </div>
                    ))}
                  </div>
                )}
                <div className="flex flex-wrap items-center gap-2 bg-white rounded border px-2.5 py-1.5 text-xs">
                  <span className="font-bold text-navy-900 text-[11px]">Diagram / UKG-LKG Activity Preset:</span>
                  <select
                    value={q.diagram_spec?.kind || ""}
                    onChange={(e) => {
                      const val = e.target.value;
                      const presets = {
                        count_shapes: { kind: "count_shapes", shape: "star", left_count: 4, right_count: 3, operator: "+" },
                        identify_shapes: { kind: "identify_shapes", shapes: ["circle", "triangle", "square", "rectangle"] },
                        clock: { kind: "clock", hour: 3, minute: 0 },
                        number_line: { kind: "number_line", start: 0, end: 10, jump_from: 2, jump_to: 7 },
                        fractions: { kind: "fractions", total_parts: 4, shaded_parts: 3 },
                        geometry: { kind: "geometry", shape: "right_triangle", labels: ["Height = 3 cm", "Base = 4 cm", "Hypotenuse = ?"] },
                        trace_pattern: { kind: "trace_pattern", pattern: "zigzag", label: "Trace from left to right" },
                        count_and_circle: { kind: "count_and_circle", shape: "apple", count: 4, choices: [2, 4, 5, 6] },
                        match_pictures: { kind: "match_pictures", pairs: [{ left_shape: "circle", left_label: "Ball", right_label: "A", right_text: "Circle" }, { left_shape: "triangle", left_label: "Cap", right_label: "B", right_text: "Triangle" }, { left_shape: "star", left_label: "Star", right_label: "C", right_text: "Star" }] },
                        odd_one_out: { kind: "odd_one_out", shapes: ["star", "star", "circle", "star"], labels: ["1", "2", "3", "4"] },
                        fill_missing: { kind: "fill_missing", items: ["A", "B", "?", "D", "?"], title: "Complete the Train Sequence" },
                      };
                      const next = [...qpForm.questions];
                      next[qIdx].diagram_spec = val ? presets[val] : null;
                      setQpForm({ ...qpForm, questions: next });
                    }}
                    className="rounded border px-2 py-1 text-xs bg-slate-50"
                  >
                    <option value="">No Diagram</option>
                    <option value="count_and_circle">UKG/LKG: Count Objects &amp; Circle Number</option>
                    <option value="trace_pattern">UKG/LKG: Trace Dotted Lines Activity</option>
                    <option value="match_pictures">UKG/LKG: Match Picture to Shape</option>
                    <option value="odd_one_out">UKG/LKG: Spot the Odd One Out</option>
                    <option value="fill_missing">UKG/LKG: Fill Missing Letter / Number Train</option>
                    <option value="count_shapes">Class 1/2: Picture Counting &amp; Add (Stars/Shapes)</option>
                    <option value="identify_shapes">Class 1/2: Identify Shapes (Circle/Triangle/Square)</option>
                    <option value="clock">Class 1/2: Analog Clock Reading</option>
                    <option value="number_line">Class 1/2: Number Line Jump</option>
                    <option value="fractions">Shaded Fraction Strip</option>
                    <option value="geometry">Geometry Triangle Diagram</option>
                  </select>
                </div>
                <QuestionDiagram spec={q.diagram_spec} />
                <div className="grid sm:grid-cols-2 gap-2">
                  <input
                    placeholder="Manual Model Answer / Key Points (Optional)"
                    value={q.correct_answer || ""}
                    onChange={(e) => {
                      const next = [...qpForm.questions];
                      next[qIdx].correct_answer = e.target.value;
                      setQpForm({ ...qpForm, questions: next });
                    }}
                    className="rounded border px-2.5 py-1 text-xs bg-white"
                  />
                  <input
                    placeholder="Manual Stepwise Valuation Split (Optional)"
                    value={q.explanation || ""}
                    onChange={(e) => {
                      const next = [...qpForm.questions];
                      next[qIdx].explanation = e.target.value;
                      setQpForm({ ...qpForm, questions: next });
                    }}
                    className="rounded border px-2.5 py-1 text-xs bg-white"
                  />
                </div>
              </div>
            ))}
          </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3">
            {creationMode !== "pdf" ? (
            <button
              type="button"
              onClick={() =>
                setQpForm({
                  ...qpForm,
                  questions: [
                    ...qpForm.questions,
                    {
                      question_type: "TWO_MARK",
                      question_text: "",
                      marks: 2,
                      correct_answer: "",
                      explanation: "",
                      diagram_spec: null,
                      match_pairs: [{ left: "", right: "" }],
                      options: [
                        { option_label: "A", option_text: "", is_correct: true },
                        { option_label: "B", option_text: "", is_correct: false },
                        { option_label: "C", option_text: "", is_correct: false },
                        { option_label: "D", option_text: "", is_correct: false },
                      ],
                    },
                  ],
                })
              }
              className="inline-flex items-center gap-1 px-4 py-2 rounded-xl border border-navy-900 text-navy-900 text-xs font-bold"
            >
              <Plus className="w-4 h-4" /> Add Question
            </button>
            ) : (
              <span className="text-[11px] font-semibold text-amber-800">PDF Upload Mode active — exact uploaded PDF will be stored &amp; served.</span>
            )}
            <button
              type="submit"
              disabled={savingQp}
              className="px-6 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-extrabold shadow"
            >
              {savingQp
                ? "Creating & Approving..."
                : qpForm.uploaded_pdf_data
                ? "Upload PDF, Approve & Ready for Download Site"
                : "Create, Approve & Generate PIN / Quiz Link"}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
