import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Languages, ArrowLeft, Phone } from "lucide-react";
import api from "../api/client";
import WhatsAppChatBox from "../components/WhatsAppChatBox";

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

        {/* WhatsApp-Style Chat Container */}
        <WhatsAppChatBox
          title="AK TUITION Official AI Assistant"
          subtitle="Admissions, Results, Fees & Classes (English / ಕನ್ನಡ)"
          avatarText="AK"
          messages={messages.map((m, idx) => ({
            id: idx,
            isMine: m.role === "user",
            senderName: m.role === "user" ? "You" : "AK Tuition AI",
            text: m.text,
            badge: m.role === "assistant" && m.mode && m.mode !== "SYSTEM" ? m.mode : null,
            timeLabel: "Now",
            isRead: true,
          }))}
          draft={input}
          onDraftChange={setInput}
          onSend={(txt) => ask(txt)}
          sending={sending}
          quickPrompts={QUICK_ENQUIRIES.map((item) => ({ label: item.label, text: item.q }))}
          placeholder="Ask in English or ಕನ್ನಡ (e.g., ಫಲಿತಾಂಶ ಹೇಗೆ ನೋಡುವುದು? / How to pay fees?)..."
          heightClass="min-h-[500px] h-[540px]"
        />
      </main>
    </div>
  );
}
