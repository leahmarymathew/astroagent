import type { ToolCall } from "../types";

const LABELS: Record<string, string> = {
  geocode_place: "Locating place…",
  compute_birth_chart: "Computing birth chart…",
  get_daily_transits: "Checking today's transits…",
  knowledge_lookup: "Searching astrology knowledge…",
};

interface Props {
  toolCalls: ToolCall[];
}

export default function ToolActivity({ toolCalls }: Props) {
  const pending = toolCalls.filter((t) => t.status === "pending");
  if (pending.length === 0) return null;

  return (
    <div className="flex flex-wrap gap-2 px-4 py-2 border-t border-[#7c6fa0]/10">
      {pending.map((tc, i) => (
        <div
          key={`${tc.name}-${i}`}
          className="flex items-center gap-1.5 rounded-full border border-[#7c6fa0]/25 bg-[#111120] px-3 py-1"
        >
          <span className="text-[#c9a84c] text-xs leading-none">✦</span>
          <span className="text-xs text-slate-400">{LABELS[tc.name] ?? tc.name}</span>
          <span className="h-1.5 w-1.5 flex-none rounded-full bg-[#7c6fa0] animate-pulse" />
        </div>
      ))}
    </div>
  );
}
