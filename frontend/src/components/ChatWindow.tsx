import { useEffect, useRef, useState } from "react";
import { SendHorizonal } from "lucide-react";
import type { Message, ToolCall } from "../types";
import MessageBubble from "./MessageBubble";
import ToolActivity from "./ToolActivity";

const SUGGESTION_CHIPS = [
  "What about my career?",
  "Tell me about my relationships",
  "What's the energy today?",
];

interface Props {
  messages: Message[];
  isLoading: boolean;
  onSendMessage: (text: string) => void;
  toolCalls: ToolCall[];
  error?: string | null;
  onRetry?: () => void;
  hasChart?: boolean;
}

export default function ChatWindow({
  messages,
  isLoading,
  onSendMessage,
  toolCalls,
  error,
  onRetry,
  hasChart,
}: Props) {
  const [input, setInput] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  const adjustHeight = () => {
    const ta = textareaRef.current;
    if (!ta) return;
    ta.style.height = "auto";
    ta.style.height = Math.min(ta.scrollHeight, 128) + "px";
  };

  const handleSend = () => {
    const text = input.trim();
    if (!text || isLoading) return;
    setInput("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";
    onSendMessage(text);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const lastMsg = messages[messages.length - 1];
  const showLoadingBubble = isLoading && (!lastMsg || lastMsg.role === "user");
  const userMessageCount = messages.filter((m) => m.role === "user").length;
  const showChips = hasChart && userMessageCount < 2 && !isLoading;

  return (
    <div className="h-full flex flex-col">
      {/* Message list */}
      <div className="flex-1 overflow-y-auto px-4 py-5 space-y-0.5">
        {messages.length === 0 && !isLoading && (
          <div className="flex h-full items-center justify-center">
            <p className="text-center text-slate-500 text-sm leading-relaxed max-w-xs px-4">
              Namaste. Share your birth details and ask me anything about your chart,
              your day, or your path.
            </p>
          </div>
        )}

        {messages.map((msg, idx) => {
          const isLast = idx === messages.length - 1;
          const isStreamingThis = isLoading && isLast && msg.role === "assistant";
          return (
            <MessageBubble key={msg.id} message={msg} isStreaming={isStreamingThis} />
          );
        })}

        {showLoadingBubble && (
          <div className="flex justify-start mb-3">
            <div className="rounded-2xl rounded-bl-sm border border-[#7c6fa0]/25 border-l-2 border-l-[#7c6fa0] bg-[#13132a] px-4 py-2.5">
              <div className="flex items-center gap-1.5 py-0.5">
                {[0, 1, 2].map((i) => (
                  <span
                    key={i}
                    className="block h-2 w-2 rounded-full bg-[#7c6fa0] animate-bounce"
                    style={{ animationDelay: `${i * 0.18}s`, animationDuration: "0.9s" }}
                  />
                ))}
              </div>
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Active tool calls strip */}
      <ToolActivity toolCalls={toolCalls} />

      {/* Error banner */}
      {error && (
        <div className="flex items-start justify-between gap-3 border-t border-red-800/40 bg-red-950/25 px-4 py-2.5">
          <p className="text-xs text-red-400 leading-snug">{error}</p>
          {onRetry && (
            <button
              onClick={onRetry}
              className="flex-none text-xs font-medium text-red-300 border border-red-700/50 rounded-md px-2.5 py-1 hover:bg-red-900/30 active:bg-red-900/50 transition-colors whitespace-nowrap"
            >
              Retry
            </button>
          )}
        </div>
      )}

      {/* Suggestion chips */}
      {showChips && (
        <div className="flex-none px-3 pb-2 flex flex-wrap gap-2">
          {SUGGESTION_CHIPS.map((chip) => (
            <button
              key={chip}
              onClick={() => onSendMessage(chip)}
              className="text-xs px-3 py-1.5 rounded-full border border-[#7c6fa0]/40 text-slate-400 hover:text-[#c9a84c] hover:border-[#c9a84c]/60 transition-colors bg-[#0f0f1a]"
            >
              {chip}
            </button>
          ))}
        </div>
      )}

      {/* Input */}
      <div className="flex-none border-t border-[#7c6fa0]/20 p-3 sm:p-4">
        <div className="flex items-end gap-2 rounded-xl border border-[#7c6fa0]/30 bg-[#13132a] px-3 py-2 focus-within:border-[#c9a84c]/40 transition-colors">
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            onChange={(e) => {
              setInput(e.target.value);
              adjustHeight();
            }}
            onKeyDown={handleKeyDown}
            disabled={isLoading}
            placeholder="Ask about your chart, transits, or anything astrological…"
            className="flex-1 resize-none bg-transparent text-sm text-white placeholder-slate-600 focus:outline-none disabled:opacity-40 overflow-hidden leading-relaxed"
            style={{ minHeight: "24px" }}
          />
          <button
            onClick={handleSend}
            disabled={isLoading || !input.trim()}
            aria-label="Send message"
            className="flex h-8 w-8 flex-none items-center justify-center rounded-lg bg-[#c9a84c] text-[#0f0f1a] hover:bg-[#d4b86a] disabled:opacity-35 disabled:cursor-not-allowed transition-colors"
          >
            <SendHorizonal size={15} strokeWidth={2.5} />
          </button>
        </div>
        <p className="mt-1.5 text-center text-[10px] text-slate-700">
          For reflective guidance only · Not medical, legal, or financial advice
        </p>
      </div>
    </div>
  );
}
