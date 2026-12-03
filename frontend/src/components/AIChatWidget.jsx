import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Bot, Send, X } from "lucide-react";
import api from "../api/client";
import ChatDiagramCard from "./ChatDiagramCard";

const QUICK_PROMPTS = [
  "Explain Photosynthesis with diagram",
  "Pythagoras Theorem & Diagram",
  "Result for AK001",
  "Teacher, Staff & Admin details",
];

export default function AIChatWidget() {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hello! I am AKTP AI Help Bot. Ask any syllabus/study question, enter an AK Roll Number (e.g. AK001) to view results, or ask for Teacher, Staff & Admin details.",
    },
  ]);

  const ask = async (questionText) => {
    const q = (questionText || input).trim();
    if (!q || sending) return;
    setInput("");
    setMessages((prev) => [...prev, { role: "user", text: q }]);
    setSending(true);
    try {
      const res = await api.post("/api/public/ai-assistant", {
        message: q,
        history: messages.slice(-6).map((m) => ({ role: m.role, text: m.text })),
      });
      setMessages((prev) => [...prev, { role: "assistant", text: res.data.reply, diagram: res.data.diagram || null }]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: "Unable to reach AKTP AI Assistant right now. Visit /results for exam results or contact +91 72042 09785.",
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="no-print fixed bottom-5 right-5 z-50">
      {!open ? (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="inline-flex items-center gap-2 px-4 py-3 rounded-full bg-[#0A2463] hover:bg-[#1E40AF] text-white shadow-xl border-2 border-[#D4AF37] text-xs sm:text-sm font-bold transition"
        >
          <Bot className="w-5 h-5 text-[#D4AF37]" />
          <span>AKTP AI Help Bot</span>
        </button>
      ) : (
        <div className="w-[330px] sm:w-[375px] bg-[#EFEAE2] rounded-2xl shadow-2xl border border-slate-300 overflow-hidden flex flex-col max-h-[510px]">
          <div className="bg-gradient-to-r from-[#075E54] to-[#0B6E61] text-white px-4 py-3 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-full bg-emerald-100 text-[#075E54] font-extrabold text-xs flex items-center justify-center">
                AK
              </div>
              <div>
                <div className="font-bold text-sm leading-tight">AKTP AI Support Desk</div>
                <Link to="/enquiry" onClick={() => setOpen(false)} className="text-[10px] text-[#25D366] hover:underline font-semibold">
                  Open Full WhatsApp-Style Chat (EN / ಕನ್ನಡ) ↗
                </Link>
              </div>
            </div>
            <button type="button" onClick={() => setOpen(false)} className="p-1 rounded-full hover:bg-white/15" aria-label="Close AI assistant">
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="p-3 space-y-2 overflow-y-auto flex-1 bg-[#EFEAE2] text-xs">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`p-2.5 rounded-2xl whitespace-pre-line leading-relaxed shadow-sm ${
                  m.role === "user"
                    ? "bg-[#D9FDD3] text-[#111B21] rounded-tr-sm ml-8 border border-[#bfe8b9]"
                    : "bg-white border border-slate-200 text-[#111B21] rounded-tl-sm mr-6"
                }`}
              >
                {m.diagram && <ChatDiagramCard diagram={m.diagram} />}
                <div>{m.text}</div>
              </div>
            ))}
            {sending && (
              <div className="p-2 rounded-2xl bg-white border text-[#667781] mr-8 italic">
                Preparing reply...
              </div>
            )}
          </div>

          <div className="px-3 py-1.5 bg-[#F0F2F5] border-t border-slate-200 flex flex-wrap gap-1">
            {QUICK_PROMPTS.map((qp) => (
              <button
                key={qp}
                type="button"
                onClick={() => ask(qp)}
                className="text-[10px] px-2.5 py-1 rounded-full bg-white text-[#075E54] hover:bg-emerald-50 font-semibold border border-emerald-200"
              >
                {qp}
              </button>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              ask();
            }}
            className="p-2.5 bg-[#F0F2F5] border-t border-slate-200 flex items-center gap-2"
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask syllabus, AK001 result, or teacher/staff info..."
              className="flex-1 rounded-full bg-white border border-slate-200 px-3.5 py-2 text-xs outline-none focus:border-[#00A884]"
            />
            <button
              type="submit"
              disabled={sending}
              className="w-8 h-8 rounded-full bg-[#00A884] hover:bg-[#008f6f] text-white inline-flex items-center justify-center disabled:opacity-50 shrink-0"
            >
              <Send className="w-3.5 h-3.5" />
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
