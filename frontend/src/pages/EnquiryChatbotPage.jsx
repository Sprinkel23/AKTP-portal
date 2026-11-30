import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Bot, Send, Languages, ArrowLeft, Phone, Sparkles } from "lucide-react";
import api from "../api/client";

const QUICK_ENQUIRIES = [
  {
    label: "Check Exam Results | ಪರೀಕ್ಷಾ ಫಲಿತಾಂಶ",
    q: "How can I check and download AK Tuition exam results?",
  },
  {
    label: "Fee Receipts & SMS | ಶುಲ್ಕ ರಸೀದಿ ಮತ್ತು ಸಂದೇಶ",
    q: "How do student fee receipts and WhatsApp/SMS notifications work?",
  },
  {
    label: "Student Sign Up & Login | ವಿದ್ಯಾರ್ಥಿ ನೋಂದಣಿ ಮತ್ತು ಲಾಗಿನ್",
    q: "How to sign up as a new student or login to Student/Parent/Staff portals?",
  },
  {
    label: "Attendance & Absent Alerts | ಹಾಜರಾತಿ ಮತ್ತು ಗೈರು ಮಾಹಿತಿ",
    q: "How does attendance tracking and parent absent alert work?",
  },
  {
    label: "Contact Director G. Akash | ನಿರ್ದೇಶಕರ ಸಂಪರ್ಕ",
    q: "What are the tuition contact details, classes taught, and Director info?",
  },
];

export default function EnquiryChatbotPage() {
  const [language, setLanguage] = useState("both"); // both | en | kn
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      mode: "SYSTEM",
      text:
        "**English:**\nWelcome to the **AK Tuition Bilingual AI Enquiry Portal**! Ask any question about results (`/results`), student admissions (Classes 1–10), fee receipts, attendance, timetables, or Staff/Teacher portals.\n\n" +
        "**ಕನ್ನಡ:**\n**AK Tuition ದ್ವಿಭಾಷಾ AI ವಿಚಾರಣಾ ಪೋರ್ಟಲ್‌ಗೆ** ಸ್ವಾಗತ! ಪರೀಕ್ಷಾ ಫಲಿತಾಂಶ (`/results`), ಪ್ರವೇಶ, ಶುಲ್ಕ ರಸೀದಿ, ಹಾಜರಾತಿ ಅಥವಾ ಪೋರ್ಟಲ್ ಬಳಕೆಯ ಕುರಿತು ಕನ್ನಡ ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಕೇಳಿ.",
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
        { role: "assistant", text: res.data.reply, mode: res.data.mode || "AKTP_GROUNDED" },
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

        {/* Chat Container */}
        <div className="flex-1 bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden flex flex-col min-h-[460px]">
          <div className="bg-slate-50 border-b px-4 py-2.5 flex items-center justify-between text-xs text-slate-600">
            <div className="inline-flex items-center gap-1.5 font-semibold text-[#081B4B]">
              <Bot className="w-4 h-4 text-[#C9A227]" /> AKTP Automatic Enquiry Chatbot
            </div>
            <div className="inline-flex items-center gap-1 text-[11px] text-emerald-700 font-semibold">
              <Sparkles className="w-3.5 h-3.5" /> Live Portal Knowledge Enabled
            </div>
          </div>

          <div className="flex-1 p-4 sm:p-6 space-y-3 overflow-y-auto max-h-[520px] bg-white">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`max-w-[88%] rounded-2xl px-4 py-3 text-xs sm:text-sm whitespace-pre-line leading-relaxed ${
                  m.role === "user"
                    ? "ml-auto bg-[#081B4B] text-white"
                    : "mr-auto bg-slate-50 border border-slate-200 text-slate-800"
                }`}
              >
                {m.text}
                {m.mode && m.role === "assistant" && m.mode !== "SYSTEM" && (
                  <div className="mt-1.5 text-[10px] text-slate-400 font-mono">Mode: {m.mode}</div>
                )}
              </div>
            ))}
            {sending && (
              <div className="mr-auto rounded-2xl px-4 py-2.5 bg-slate-50 border text-xs text-slate-500 italic">
                ಉತ್ತರ ಸಿದ್ಧಪಡಿಸಲಾಗುತ್ತಿದೆ / Preparing response...
              </div>
            )}
          </div>

          <div className="px-4 py-2.5 bg-slate-50 border-t flex flex-wrap gap-1.5">
            {QUICK_ENQUIRIES.map((item) => (
              <button
                key={item.label}
                type="button"
                onClick={() => ask(item.q)}
                className="text-[11px] px-3 py-1 rounded-full bg-white border border-blue-200 text-[#081B4B] hover:bg-blue-50 font-semibold"
              >
                {item.label}
              </button>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              ask();
            }}
            className="p-3 sm:p-4 bg-white border-t flex gap-2"
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask in English or ಕನ್ನಡ (e.g., ಫಲಿತಾಂಶ ಹೇಗೆ ನೋಡುವುದು? / How to pay fees?)..."
              className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-[#081B4B]"
            />
            <button
              type="submit"
              disabled={sending}
              className="px-5 py-2.5 rounded-xl bg-[#081B4B] hover:bg-blue-800 text-white text-sm font-bold inline-flex items-center gap-1.5 disabled:opacity-60"
            >
              <Send className="w-4 h-4" /> Ask AI
            </button>
          </form>
        </div>
      </main>
    </div>
  );
}
