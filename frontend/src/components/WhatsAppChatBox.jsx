import React, { useEffect, useRef } from "react";
import { CheckCheck, RefreshCw, Send } from "lucide-react";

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
}) {
  const scrollRef = useRef(null);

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
            <div className="font-bold text-sm sm:text-base truncate">{title}</div>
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
            title="Refresh Messages"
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
                  className={`relative max-w-[84%] sm:max-w-[72%] px-3.5 py-2 shadow-sm text-xs sm:text-sm leading-relaxed whitespace-pre-line ${
                    mine
                      ? "bg-[#D9FDD3] text-[#111B21] rounded-2xl rounded-tr-sm border border-[#bfe8b9]"
                      : "bg-white text-[#111B21] rounded-2xl rounded-tl-sm border border-slate-200/80"
                  }`}
                >
                  {!mine && m.senderName && (
                    <div className="text-[11px] font-bold text-[#075E54] mb-0.5">{m.senderName}</div>
                  )}
                  <div>{m.text}</div>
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
              Sending / preparing response...
            </div>
          </div>
        )}
      </div>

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

      {/* WhatsApp Input Composer Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (draft.trim() && onSend) onSend(draft);
        }}
        className="px-3 py-2.5 bg-[#F0F2F5] border-t border-slate-200 flex items-center gap-2"
      >
        <input
          value={draft}
          onChange={(e) => onDraftChange && onDraftChange(e.target.value)}
          placeholder={placeholder}
          className="flex-1 rounded-full bg-white border border-slate-200 px-4 py-2.5 text-sm outline-none focus:border-[#00A884] shadow-inner"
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
