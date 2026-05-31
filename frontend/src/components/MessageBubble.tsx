import { useState } from "react";
import type { Message } from "../types";
import LoadingDots from "./LoadingDots";

interface Props {
  message: Message;
  isStreaming?: boolean;
}

export default function MessageBubble({ message, isStreaming }: Props) {
  const [toolsExpanded, setToolsExpanded] = useState(false);
  const isUser = message.role === "user";
  const hasCalls = (message.toolCalls?.length ?? 0) > 0;
  const showDots = isStreaming && message.content === "";

  return (
    <div className={`flex mb-3 ${isUser ? "justify-end" : "justify-start"}`}>
      <div className="flex flex-col gap-1.5 max-w-[85%] sm:max-w-[75%]">
        <div
          className={
            isUser
              ? "rounded-2xl rounded-br-sm bg-[#c9a84c] px-4 py-2.5 text-sm font-medium text-[#0f0f1a] leading-relaxed"
              : "rounded-2xl rounded-bl-sm border border-[#7c6fa0]/25 border-l-2 border-l-[#7c6fa0] bg-[#13132a] px-4 py-2.5 text-sm text-slate-200 leading-relaxed"
          }
        >
          {showDots ? (
            <LoadingDots />
          ) : (
            message.content.split("\n").map((line, i, arr) => (
              <span key={i}>
                {line}
                {i < arr.length - 1 && <br />}
              </span>
            ))
          )}
          {isStreaming && message.content !== "" && (
            <div className="shimmer-line mt-1.5" />
          )}
        </div>

        {hasCalls && (
          <button
            onClick={() => setToolsExpanded((v) => !v)}
            className="self-start flex items-center gap-1 text-xs text-slate-600 hover:text-slate-400 transition-colors pl-1"
          >
            <span className="text-[#c9a84c]">✦</span>
            {toolsExpanded ? "Hide" : "Show"} tool calls ({message.toolCalls!.length})
          </button>
        )}

        {hasCalls && toolsExpanded && (
          <div className="rounded-xl border border-[#7c6fa0]/15 bg-[#0f0f1a] px-3 py-2 space-y-1">
            {message.toolCalls!.map((tc, i) => (
              <div key={i} className="flex items-center gap-2 text-xs text-slate-500">
                <span className="text-[#c9a84c]">✦</span>
                <span className="text-slate-400">{tc.name}</span>
                {tc.status === "done" && (
                  <span className="text-emerald-600 text-[10px]">✓ done</span>
                )}
                {tc.status === "error" && (
                  <span className="text-red-500 text-[10px]">✗ error</span>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
