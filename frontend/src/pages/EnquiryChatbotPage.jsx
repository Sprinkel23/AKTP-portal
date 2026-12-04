import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Languages, Phone, Send } from "lucide-react";
import api from "../api/client";
import WhatsAppChatBox from "../components/WhatsAppChatBox";

const QUICK_ENQUIRIES = [
  {
    label: "Photosynthesis + Diagram | ದ್ಯುತಿಸಂಶ್ಲೇಷಣೆ",
    q: "Explain Photosynthesis with labeled diagram and equation.",
  },
  {
    label: "Pythagoras + Triangle Diagram | ಗಣಿತ ಚಿತ್ರ",
    q: "Explain Pythagoras Theorem with right triangle diagram and solved example.",
  },
  {
    label: "Enter AK Roll No. Result (AK001) | ಫಲಿತಾಂಶ",
    q: "Show published exam result for roll number AK001",
  },
  {
    label: "Teacher, Staff & Admin Details | ಶಿಕ್ಷಕರು ಮತ್ತು ಆಡಳಿತ",
    q: "Show all Teacher, Staff, and Admin / Director details and login links.",
  },
  {
    label: "Water Cycle / Electric Circuit Diagram | ವಿಜ್ಞಾನ ಚಿತ್ರ",
    q: "Draw and explain Water Cycle with diagram steps.",
  },
  {
    label: "LKG – Class 10 Syllabus | ಪಠ್ಯಕ್ರಮ",
    q: "Share complete class-wise syllabus and subjects taught at AK Tuition (LKG, UKG to Class 10).",
  },
];

export default function EnquiryChatbotPage() {
  const [language, setLanguage] = useState("both"); // both | en | kn
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [classList, setClassList] = useState([]);
  const [enqForm, setEnqForm] = useState({
    name: "",
    student_name: "",
    phone: "",
    student_class: "",
    email: "",
    message: "",
  });
  const [enqBusy, setEnqBusy] = useState(false);
  const [enqError, setEnqError] = useState("");
  const [enqSuccess, setEnqSuccess] = useState(null);

  useEffect(() => {
    api.get("/api/public/classes").then((r) => setClassList(r.data || [])).catch(() => {});
  }, []);

  const submitParentEnquiry = async (e) => {
    e.preventDefault();
    setEnqError("");
    if (!enqForm.name.trim() || !enqForm.phone.trim() || !enqForm.message.trim()) {
      setEnqError("Please enter Parent Name, WhatsApp Mobile Number, and Enquiry Message.");
      return;
    }
    setEnqBusy(true);
    try {
      const res = await api.post("/api/public/contact", {
        name: enqForm.name.trim(),
        student_name: enqForm.student_name.trim() || null,
        phone: enqForm.phone.trim(),
        student_class: enqForm.student_class.trim() || null,
        email: enqForm.email.trim() || null,
        message: enqForm.message.trim(),
      });
      setEnqSuccess(res.data);
      setEnqForm({ name: "", student_name: "", phone: "", student_class: "", email: "", message: "" });
      if (res.data?.whatsapp_url) {
        const waWin = window.open(res.data.whatsapp_url, "_blank", "noopener,noreferrer");
        if (!waWin) {
          window.location.href = res.data.whatsapp_url;
        }
      }
    } catch (err) {
      setEnqError(err.response?.data?.detail || "Could not submit enquiry. Please check fields.");
    } finally {
      setEnqBusy(false);
    }
  };
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      mode: "SYSTEM",
      text:
        "**English:**\nWelcome to the **AKTP ChatGPT-Style AI Help Bot**! Ask any academic or syllabus question (LKG/UKG to Class 10), type an **AK Roll Number** (like `AK001`) to get instant results, or ask for **Teacher, Staff & Admin details**.\n\n" +
        "**ಕನ್ನಡ:**\n**AK Tuition AI ಸಹಾಯಕ ಬೋಟ್‌ಗೆ** ಸ್ವಾಗತ! ಪಠ್ಯಕ್ರಮ (Syllabus), ಯಾವುದೇ ವಿಷಯದ ಪ್ರಶ್ನೆಗಳು, ನಿಮ್ಮ **AK ರೋಲ್ ಸಂಖ್ಯೆ** (ಉದಾ: `AK001`) ಫಲಿತಾಂಶ ಅಥವಾ **ಶಿಕ್ಷಕರು, ಸಿಬ್ಬಂದಿ ಮತ್ತು ಆಡಳಿತ** ವಿವರಗಳನ್ನು ಇಲ್ಲಿ ಕೇಳಿ.",
    },
  ]);

  const ask = async (customText) => {
    const q = (customText || input).trim();
    if (!q || sending) return;
    setInput("");
    setMessages((prev) => [...prev, { role: "user", text: q }]);
    setSending(true);
    try {
      const res = await api.post("/api/public/ai-assistant", {
        message: q,
        language,
        history: messages.slice(-6).map((m) => ({ role: m.role, text: m.text })),
      });
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.data.reply,
          diagram: res.data.diagram || null,
          mode: res.data.mode || "AKTP_GROUNDED",
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          mode: "OFFLINE",
          text:
            "English: Unable to reach AKTP AI Server right now. Call +91 72042 09785 or open /results.\nಕನ್ನಡ: ಪ್ರಸ್ತುತ AI ಸೇವೆಗೆ ಸಂಪರ್ಕ ಸಾಧ್ಯವಾಗುತ್ತಿಲ್ಲ. ದಯವಿಟ್ಟು +91 72042 09785 ಗೆ ಕರೆ ಮಾಡಿ.",
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#eef2f6] flex flex-col">
      {/* Institutional Header */}
      <header className="bg-[#081B4B] text-white border-b-4 border-[#C9A227] shadow-sm">
        <div className="max-w-5xl mx-auto px-4 py-3.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <img src="/ak-tuition-logo.png" alt="AK Tuition Logo" className="w-11 h-11 object-contain" />
            <div>
              <div className="font-bold text-lg tracking-wide leading-tight">AK TUITION — AI ENQUIRY PORTAL</div>
              <div className="text-[11px] text-[#E8C547] font-semibold uppercase tracking-wider">
                Bilingual Support: English &amp; ಕನ್ನಡ (Kannada) • Directed by G. Akash, B.E.
              </div>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
            <Link to="/" className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20">
              <ArrowLeft className="w-3.5 h-3.5" /> Portal Login
            </Link>
            <Link to="/results" className="px-3 py-1.5 rounded-lg bg-[#C9A227] text-[#081B4B] font-bold">
              Results Portal
            </Link>
            <a href="tel:+917204209785" className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20">
              <Phone className="w-3.5 h-3.5" /> +91 72042 09785
            </a>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-5xl w-full mx-auto px-4 py-6 flex flex-col gap-4">
        {/* Official Parent / Student Enquiry Form -> Saves to Admin Portal & Direct WhatsApp */}
        <section className="bg-white rounded-2xl p-5 border-2 border-[#081B4B] shadow-sm space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-extrabold text-sm sm:text-base text-[#081B4B]">
                Parent &amp; Student Admission Enquiry (Direct WhatsApp + Admin Portal Inbox)
              </h2>
              <p className="text-xs text-slate-600">
                Fill your details below — your enquiry appears immediately in <strong>AK Tuition Admin Portal</strong> and navigates directly to <strong>WhatsApp</strong> ready to send.
              </p>
            </div>
            <span className="px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-800 text-[11px] font-bold">
              Instant WhatsApp + Admin Alert
            </span>
          </div>

          {enqError && (
            <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs font-semibold text-red-700">
              {enqError}
            </div>
          )}

          {enqSuccess && (
            <div className="p-4 rounded-xl bg-emerald-50 border-2 border-emerald-400 text-xs text-emerald-900 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-start gap-2">
                <CheckCircle2 className="w-5 h-5 text-emerald-700 shrink-0 mt-0.5" />
                <div>
                  <div className="font-extrabold text-sm">{enqSuccess.message}</div>
                  <div className="text-[11px] text-emerald-800 mt-0.5">
                    If WhatsApp did not open automatically, click the green button on the right to send your pre-filled WhatsApp message now.
                  </div>
                </div>
              </div>
              {enqSuccess.whatsapp_url && (
                <a
                  href={enqSuccess.whatsapp_url}
                  target="_blank"
                  rel="noreferrer"
                  className="px-4 py-2 rounded-xl bg-[#25D366] hover:bg-[#1ebd59] text-white font-extrabold inline-flex items-center gap-1.5 shrink-0 shadow"
                >
                  <Send className="w-3.5 h-3.5" /> Open WhatsApp Message Now
                </a>
              )}
            </div>
          )}

          <form onSubmit={submitParentEnquiry} className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <input
              required
              placeholder="Parent / Guardian Name *"
              value={enqForm.name}
              onChange={(e) => setEnqForm({ ...enqForm, name: e.target.value })}
              className="rounded-xl border border-slate-300 px-3 py-2.5 bg-white"
            />
            <input
              placeholder="Student Name (Optional)"
              value={enqForm.student_name}
              onChange={(e) => setEnqForm({ ...enqForm, student_name: e.target.value })}
              className="rounded-xl border border-slate-300 px-3 py-2.5 bg-white"
            />
            <input
              required
              type="tel"
              placeholder="Parent Mobile / WhatsApp No. *"
              value={enqForm.phone}
              onChange={(e) => setEnqForm({ ...enqForm, phone: e.target.value })}
              className="rounded-xl border border-slate-300 px-3 py-2.5 bg-white"
            />
            <select
              value={enqForm.student_class}
              onChange={(e) => setEnqForm({ ...enqForm, student_class: e.target.value })}
              className="rounded-xl border border-slate-300 px-3 py-2.5 bg-white"
            >
              <option value="">Select Class (Optional)</option>
              {Array.from(new Set(classList.map((c) => c.name))).map((clsName) => (
                <option key={clsName} value={clsName}>{clsName}</option>
              ))}
              <option value="General Enquiry">General Enquiry</option>
            </select>
            <input
              type="email"
              placeholder="Email (Optional)"
              value={enqForm.email}
              onChange={(e) => setEnqForm({ ...enqForm, email: e.target.value })}
              className="rounded-xl border border-slate-300 px-3 py-2.5 bg-white"
            />
            <input
              required
              placeholder="Your Enquiry / Admission Question / Preferred Timing *"
              value={enqForm.message}
              onChange={(e) => setEnqForm({ ...enqForm, message: e.target.value })}
              className="sm:col-span-2 lg:col-span-2 rounded-xl border border-slate-300 px-3 py-2.5 bg-white"
            />
            <button
              type="submit"
              disabled={enqBusy}
              className="px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-extrabold inline-flex items-center justify-center gap-1.5 disabled:opacity-60 shadow"
            >
              <Send className="w-3.5 h-3.5" /> {enqBusy ? "Sending..." : "Send to WhatsApp & Admin"}
            </button>
          </form>
        </section>

        {/* Language selector bar */}
        <div className="bg-white rounded-xl p-4 border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs sm:text-sm font-bold text-[#081B4B]">
            <Languages className="w-5 h-5 text-blue-700" />
            <span>Select Response Language / ಭಾಷೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ:</span>
          </div>
          <div className="flex flex-wrap gap-2 text-xs font-bold">
            {[
              { id: "both", label: "English + ಕನ್ನಡ (Both)" },
              { id: "en", label: "English Only" },
              { id: "kn", label: "ಕನ್ನಡ ಮಾತ್ರ (Kannada)" },
            ].map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setLanguage(opt.id)}
                className={`px-3.5 py-1.5 rounded-lg border transition ${
                  language === opt.id
                    ? "bg-[#081B4B] text-white border-[#081B4B]"
                    : "bg-slate-50 text-slate-700 border-slate-300 hover:bg-slate-100"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {/* WhatsApp-Style Chat Container */}
        <WhatsAppChatBox
          title="AK TUITION Official AI Help Bot"
          subtitle="ChatGPT-Style Academic, Roll No. Results & Directory (EN / ಕನ್ನಡ)"
          avatarText="AK"
          messages={messages.map((m, idx) => ({
            id: idx,
            isMine: m.role === "user",
            senderName: m.role === "user" ? "You" : "AKTP AI Bot",
            text: m.text,
            diagram: m.diagram || null,
            badge: m.role === "assistant" && m.mode && m.mode !== "SYSTEM" ? m.mode : null,
            timeLabel: "Now",
            isRead: true,
          }))}
          draft={input}
          onDraftChange={setInput}
          onSend={(txt) => ask(txt)}
          sending={sending}
          quickPrompts={QUICK_ENQUIRIES.map((item) => ({ label: item.label, text: item.q }))}
          placeholder="Ask anything (e.g. 'AK001' for result, 'Class 10 syllabus', 'Teacher & Staff details')..."
          heightClass="min-h-[500px] h-[540px]"
        />
      </main>
    </div>
  );
}
