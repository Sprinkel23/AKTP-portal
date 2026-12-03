import React, { useEffect, useRef, useState } from "react";
import { CheckCheck, ClipboardList, Copy, Download, ExternalLink, FileText, Paperclip, RefreshCw, Send, X } from "lucide-react";
import ChatDiagramCard from "./ChatDiagramCard";

function renderInlineFormatted(str) {
  const parts = String(str || "").split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((p, idx) => {
    if (p.startsWith("**") && p.endsWith("**") && p.length > 4) {
      return <strong key={idx} className="font-bold text-[#081B4B]">{p.slice(2, -2)}</strong>;
    }
    if (p.startsWith("`") && p.endsWith("`") && p.length > 2) {
      return <code key={idx} className="px-1 py-0.5 rounded bg-slate-100 text-[#7C1D24] font-mono text-[11px]">{p.slice(1, -1)}</code>;
    }
    return <React.Fragment key={idx}>{p}</React.Fragment>;
  });
}

function FormattedChatText({ text }) {
  const lines = String(text || "").split("\n");
  return (
    <div className="space-y-1">
      {lines.map((line, i) => {
        const trimmed = line.trim();
        if (!trimmed) return <div key={i} className="h-1" />;
        if (trimmed.startsWith("### ")) {
          return <div key={i} className="font-extrabold text-[#081B4B] text-xs sm:text-sm pt-0.5">{renderInlineFormatted(trimmed.slice(4))}</div>;
        }
        if (trimmed.startsWith("## ")) {
          return <div key={i} className="font-extrabold text-[#081B4B] text-sm pt-0.5">{renderInlineFormatted(trimmed.slice(3))}</div>;
        }
        return <div key={i}>{renderInlineFormatted(line)}</div>;
      })}
    </div>
  );
}

const WHATSAPP_BG_SVG = `url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23c8bfb2' fill-opacity='0.22'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")`;

export default function WhatsAppChatBox({
  title = "Support Chat",
  subtitle = "Direct Messaging • Online",
  avatarText = "AK",
  messages = [],
  draft = "",
  onDraftChange,
  onSend,
  sending = false,
  quickPrompts = [],
  placeholder = "Type a message...",
  emptyText = "No messages yet. Start the conversation below!",
  heightClass = "h-[520px]",
  onRefresh = null,
  isLive = true,
  onAttachFile = null,
  quizzes = [],
  onSendQuiz = null,
  onDownloadAttachment = null,
  onCopyQuizLink = null,
}) {
  const scrollRef = useRef(null);
  const fileInputRef = useRef(null);
  const [showQuizPicker, setShowQuizPicker] = useState(false);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages.length, sending]);

  return (
    <div className={`flex flex-col rounded-2xl overflow-hidden border border-slate-300 shadow-lg bg-[#EFEAE2] ${heightClass}`}>
      {/* Authentic WhatsApp Deep Teal Header */}
      <div className="bg-gradient-to-r from-[#075E54] to-[#0B6E61] text-white px-4 py-3 flex items-center justify-between shadow-sm">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-10 h-10 rounded-full bg-emerald-100 text-[#075E54] font-extrabold text-sm flex items-center justify-center shrink-0 border border-white/30">
            {avatarText}
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="font-bold text-sm sm:text-base truncate">{title}</span>
              {isLive && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#25D366]/20 border border-[#25D366]/60 text-[10px] font-extrabold text-emerald-100 uppercase tracking-wide shrink-0">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#25D366] animate-pulse" />
                  Live
                </span>
              )}
            </div>
            <div className="flex items-center gap-1.5 text-[11px] text-emerald-100 truncate">
              <span className="w-2 h-2 rounded-full bg-[#25D366] inline-block shrink-0" />
              <span className="truncate">{subtitle}</span>
            </div>
          </div>
        </div>
        {onRefresh && (
          <button
            type="button"
            onClick={onRefresh}
            title="Sync Messages Now"
            className="p-2 rounded-full hover:bg-white/15 text-white/90 transition shrink-0"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Wallpaper Message Thread */}
      <div
        ref={scrollRef}
        style={{ backgroundImage: WHATSAPP_BG_SVG }}
        className="flex-1 overflow-y-auto px-3 sm:px-5 py-4 space-y-2.5 bg-[#EFEAE2]"
      >
        {messages.length === 0 ? (
          <div className="flex justify-center my-8">
            <div className="bg-[#FFF5C4] text-[#54656F] text-xs font-medium px-4 py-2 rounded-xl shadow-sm border border-amber-200/70 text-center max-w-md">
              {emptyText}
            </div>
          </div>
        ) : (
          messages.map((m, idx) => {
            const mine = Boolean(m.isMine);
            return (
              <div key={m.id || idx} className={`flex ${mine ? "justify-end" : "justify-start"}`}>
                <div
                  className={`relative max-w-[86%] sm:max-w-[74%] px-3.5 py-2 shadow-sm text-xs sm:text-sm leading-relaxed whitespace-pre-line ${
                    mine
                      ? "bg-[#D9FDD3] text-[#111B21] rounded-2xl rounded-tr-sm border border-[#bfe8b9]"
                      : "bg-white text-[#111B21] rounded-2xl rounded-tl-sm border border-slate-200/80"
                  }`}
                >
                  {!mine && m.senderName && (
                    <div className="text-[11px] font-bold text-[#075E54] mb-0.5">{m.senderName}</div>
                  )}

                  {/* Image Attachment Preview */}
                  {m.attachment_kind === "IMAGE" && m.attachment_preview_url && (
                    <div className="mb-2 rounded-xl overflow-hidden border border-black/10 bg-white">
                      <img
                        src={m.attachment_preview_url}
                        alt={m.attachment_name || "Chat image"}
                        className="max-h-56 w-full object-contain bg-slate-50"
                      />
                    </div>
                  )}

                  {/* Generic File / PDF Attachment Card */}
                  {m.has_attachment && (
                    <div className="mb-2 flex items-center justify-between gap-2.5 p-2.5 rounded-xl bg-black/5 border border-black/10">
                      <div className="flex items-center gap-2 min-w-0">
                        <div className="w-8 h-8 rounded-lg bg-[#075E54] text-white flex items-center justify-center shrink-0">
                          <FileText className="w-4 h-4" />
                        </div>
                        <div className="min-w-0">
                          <div className="text-xs font-bold text-[#111B21] truncate">
                            {m.attachment_name || "Attached File"}
                          </div>
                          <div className="text-[10px] text-slate-500 truncate">
                            {m.attachment_mime || "Document"}
                          </div>
                        </div>
                      </div>
                      {onDownloadAttachment && (
                        <button
                          type="button"
                          onClick={() => onDownloadAttachment(m)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-[#075E54] hover:bg-[#064e46] text-white text-[11px] font-bold shrink-0"
                        >
                          <Download className="w-3.5 h-3.5" /> Open
                        </button>
                      )}
                    </div>
                  )}

                  {/* Interactive Quiz Card inside Live Chat */}
                  {m.attachment_kind === "QUIZ" && m.quiz_share_code && (
                    <div className="mb-2 p-3 rounded-xl bg-gradient-to-br from-[#081B4B] to-[#1E40AF] text-white shadow-sm space-y-2 border border-blue-900">
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1 text-[10px] font-extrabold uppercase tracking-wider bg-[#C9A227] text-[#081B4B] px-2 py-0.5 rounded-full">
                          <ClipboardList className="w-3 h-3" /> Live Quiz
                        </span>
                        <span className="text-[10px] font-mono text-blue-100">{m.quiz_share_code}</span>
                      </div>
                      <div className="font-bold text-xs sm:text-sm leading-snug">
                        {m.quiz_title || "Interactive Quiz"}
                      </div>
                      {(m.quiz_total_marks || m.quiz_question_count) && (
                        <div className="text-[11px] text-blue-100">
                          {m.quiz_question_count || "?"} Qs • {m.quiz_total_marks || "?"} Marks • {m.quiz_duration_minutes || 30} mins
                        </div>
                      )}
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {m.quiz_url && (
                          <a
                            href={m.quiz_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white text-[#081B4B] text-[11px] font-extrabold hover:bg-blue-50"
                          >
                            Open Quiz <ExternalLink className="w-3 h-3" />
                          </a>
                        )}
                        {m.quiz_url && onCopyQuizLink && (
                          <button
                            type="button"
                            onClick={() => onCopyQuizLink(m.quiz_url, m.quiz_title || m.quiz_share_code)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white/15 hover:bg-white/25 text-white text-[11px] font-bold"
                          >
                            <Copy className="w-3 h-3" /> Copy Link
                          </button>
                        )}
                      </div>
                    </div>
                  )}

                  {m.diagram && <ChatDiagramCard diagram={m.diagram} />}

                  {m.text && <FormattedChatText text={m.text} />}

                  <div className="mt-1 flex items-center justify-end gap-1.5 text-[10px] text-[#667781]">
                    {m.badge && <span className="font-mono text-[9px] text-slate-400">{m.badge}</span>}
                    {m.timeLabel && <span>{m.timeLabel}</span>}
                    {mine && (
                      <CheckCheck
                        className={`w-3.5 h-3.5 ${m.isRead ? "text-[#53BDEB]" : "text-[#667781]"}`}
                      />
                    )}
                  </div>
                </div>
              </div>
            );
          })
        )}
        {sending && (
          <div className="flex justify-start">
            <div className="bg-white text-[#667781] text-xs italic px-3.5 py-2 rounded-2xl rounded-tl-sm shadow-sm">
              Sending message / attachment...
            </div>
          </div>
        )}
      </div>

      {/* Share Quiz Floating Drawer above Composer */}
      {showQuizPicker && onSendQuiz && (
        <div className="px-3 py-2.5 bg-blue-50 border-t border-blue-200 max-h-48 overflow-y-auto space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-extrabold text-[#081B4B] flex items-center gap-1.5">
              <ClipboardList className="w-3.5 h-3.5" /> Select a Quiz / Question Paper to Add in Live Chat:
            </span>
            <button
              type="button"
              onClick={() => setShowQuizPicker(false)}
              className="p-1 rounded hover:bg-blue-100 text-slate-600"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
          {quizzes.length === 0 ? (
            <div className="text-[11px] text-slate-500">
              No quizzes created yet. Create a Quiz / Question Paper in QP &amp; Quiz Creator first!
            </div>
          ) : (
            <div className="grid sm:grid-cols-2 gap-1.5">
              {quizzes.map((qz) => (
                <button
                  key={qz.id}
                  type="button"
                  disabled={sending}
                  onClick={() => {
                    onSendQuiz(qz, draft);
                    setShowQuizPicker(false);
                  }}
                  className="text-left p-2 rounded-xl bg-white border border-blue-200 hover:border-[#081B4B] hover:bg-blue-50/50 transition flex items-center justify-between gap-2"
                >
                  <div className="min-w-0">
                    <div className="font-bold text-xs text-[#081B4B] truncate">{qz.title}</div>
                    <div className="text-[10px] text-slate-500 truncate">
                      {qz.share_code || `AKQP-${qz.id}`} • {qz.total_marks} Marks
                    </div>
                  </div>
                  <span className="text-[10px] font-extrabold px-2 py-1 rounded-lg bg-[#081B4B] text-white shrink-0">
                    Send Quiz
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Quick Prompts */}
      {quickPrompts.length > 0 && (
        <div className="px-3 py-2 bg-[#F0F2F5] border-t border-slate-200 flex flex-wrap gap-1.5">
          {quickPrompts.map((item) => (
            <button
              key={item.label}
              type="button"
              onClick={() => onSend && onSend(item.text)}
              className="text-[11px] px-3 py-1 rounded-full bg-white border border-emerald-200 text-[#075E54] hover:bg-emerald-50 font-semibold shadow-sm transition"
            >
              {item.label}
            </button>
          ))}
        </div>
      )}

      {/* Hidden File Input */}
      {onAttachFile && (
        <input
          ref={fileInputRef}
          type="file"
          className="hidden"
          accept=".pdf,.png,.jpg,.jpeg,.webp,.doc,.docx,.txt,.csv,.xlsx,.xls"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) {
              onAttachFile(f, draft);
              e.target.value = "";
            }
          }}
        />
      )}

      {/* WhatsApp Input Composer Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (draft.trim() && onSend) onSend(draft);
        }}
        className="px-3 py-2.5 bg-[#F0F2F5] border-t border-slate-200 flex items-center gap-2"
      >
        {onAttachFile && (
          <button
            type="button"
            disabled={sending}
            onClick={() => fileInputRef.current?.click()}
            title="Attach File (PDF, Image, Question Paper, Doc)"
            className="w-9 h-9 rounded-full bg-white border border-slate-300 hover:bg-emerald-50 text-[#075E54] flex items-center justify-center shrink-0 transition"
          >
            <Paperclip className="w-4 h-4" />
          </button>
        )}
        {onSendQuiz && (
          <button
            type="button"
            disabled={sending}
            onClick={() => setShowQuizPicker((v) => !v)}
            title="Add Quiz to Live Chat"
            className={`inline-flex items-center gap-1 px-2.5 h-9 rounded-full border text-xs font-extrabold shrink-0 transition ${
              showQuizPicker
                ? "bg-[#081B4B] text-white border-[#081B4B]"
                : "bg-white text-[#081B4B] border-slate-300 hover:bg-blue-50"
            }`}
          >
            <ClipboardList className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Add Quiz</span>
          </button>
        )}
        <input
          value={draft}
          onChange={(e) => onDraftChange && onDraftChange(e.target.value)}
          placeholder={placeholder}
          className="flex-1 min-w-0 rounded-full bg-white border border-slate-200 px-4 py-2 text-sm outline-none focus:border-[#00A884] shadow-inner"
        />
        <button
          type="submit"
          disabled={sending || !draft.trim()}
          className="w-10 h-10 rounded-full bg-[#00A884] hover:bg-[#008f6f] text-white flex items-center justify-center shadow transition disabled:opacity-50 shrink-0"
          title="Send Message"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>
    </div>
  );
}
