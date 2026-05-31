import { useEffect, useRef, useState } from "react";
import type { BirthDetails, Message, ToolCall } from "./types";
import { streamChat, getChart } from "./api";
import BirthForm from "./components/BirthForm";
import ChatWindow from "./components/ChatWindow";
import ChartDisplay from "./components/ChartDisplay";

const STORAGE_KEY = "astroagent_session";

interface StoredSession {
  sessionId: string;
  birthDetails: BirthDetails;
  messages: Message[];
  chartData: Record<string, unknown> | null;
}

function readStoredSession(): StoredSession | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as StoredSession) : null;
  } catch {
    return null;
  }
}

export default function App() {
  // All state is lazily initialised from localStorage on first render
  const [initial] = useState<StoredSession | null>(readStoredSession);

  const [sessionId] = useState<string>(() => initial?.sessionId ?? crypto.randomUUID());
  const [birthDetails, setBirthDetails] = useState<BirthDetails | null>(
    () => initial?.birthDetails ?? null,
  );
  const [messages, setMessages] = useState<Message[]>(() => initial?.messages ?? []);
  const [chartData, setChartData] = useState<Record<string, unknown> | null>(
    () => initial?.chartData ?? null,
  );
  const [isLoading, setIsLoading] = useState(false);
  const [activeToolCalls, setActiveToolCalls] = useState<ToolCall[]>([]);
  const [chatError, setChatError] = useState<string | null>(null);

  // Skip auto-send if we're restoring a session that already has messages
  const autoSentRef = useRef((initial?.messages?.length ?? 0) > 0);
  const lastUserMessageRef = useRef("");

  // Persist session whenever key state changes (skipped until birthDetails exists)
  useEffect(() => {
    if (!birthDetails) return;
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          sessionId,
          birthDetails,
          messages,
          chartData,
        } satisfies StoredSession),
      );
    } catch {
      // Ignore storage quota errors
    }
  }, [sessionId, birthDetails, messages, chartData]);

  async function sendMessage(text: string, details?: BirthDetails) {
    if (isLoading) return;

    lastUserMessageRef.current = text;
    setChatError(null);

    setMessages((prev) => [
      ...prev,
      { id: crypto.randomUUID(), role: "user", content: text },
    ]);
    setIsLoading(true);
    setActiveToolCalls([]);

    let assistantId: string | null = null;
    let content = "";
    let pendingToolCalls: ToolCall[] = [];

    try {
      for await (const event of streamChat(text, sessionId, details)) {
        if (event.type === "token") {
          const chunk = event.content ?? "";
          if (!assistantId) {
            assistantId = crypto.randomUUID();
            content = chunk;
            setMessages((prev) => [
              ...prev,
              { id: assistantId!, role: "assistant", content },
            ]);
          } else {
            content += chunk;
            const id = assistantId;
            setMessages((prev) =>
              prev.map((m) => (m.id === id ? { ...m, content } : m)),
            );
          }
        } else if (event.type === "tool_call") {
          const tc: ToolCall = {
            name: event.name ?? "",
            input: event.input ?? {},
            status: "pending",
          };
          pendingToolCalls = [...pendingToolCalls, tc];
          setActiveToolCalls([...pendingToolCalls]);
        } else if (event.type === "tool_result") {
          const name = event.name ?? "";
          pendingToolCalls = pendingToolCalls.map((tc) =>
            tc.name === name ? { ...tc, status: "done" as const, result: event.content } : tc,
          );
          setActiveToolCalls([...pendingToolCalls]);
        } else if (event.type === "done") {
          if (assistantId) {
            const id = assistantId;
            const finalCalls = [...pendingToolCalls];
            setMessages((prev) =>
              prev.map((m) => (m.id === id ? { ...m, toolCalls: finalCalls } : m)),
            );
          }
          setActiveToolCalls([]);
          const chart = await getChart(sessionId);
          console.log("[getChart] result:", chart);
          if (chart) setChartData(chart);
        } else if (event.type === "error") {
          throw new Error(event.content ?? "The server returned an error.");
        }
      }
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : "Something went wrong. Please try again.";
      setChatError(msg);
      // Remove an empty assistant placeholder if no tokens were received
      if (assistantId && !content) {
        const id = assistantId;
        setMessages((prev) => prev.filter((m) => m.id !== id));
      }
    } finally {
      setIsLoading(false);
      setActiveToolCalls([]);
    }
  }

  const sendRef = useRef(sendMessage);
  sendRef.current = sendMessage;

  useEffect(() => {
    if (birthDetails && !autoSentRef.current) {
      autoSentRef.current = true;
      sendRef.current(
        "I've shared my birth details. Please give me an overview of my natal chart.",
        birthDetails,
      );
    }
  }, [birthDetails]);

  const handleRetry = () => {
    setChatError(null);
    if (lastUserMessageRef.current) {
      sendMessage(lastUserMessageRef.current, birthDetails ?? undefined);
    }
  };

  const startNewReading = () => {
    localStorage.removeItem(STORAGE_KEY);
    window.location.reload();
  };

  if (!birthDetails) {
    return <BirthForm onSubmit={setBirthDetails} />;
  }

  return (
    <div
      className="flex flex-col overflow-hidden"
      style={{ height: "100dvh", background: "#0f0f1a" }}
    >
      {/* Header */}
      <header className="flex-none flex items-center gap-2 border-b border-[#7c6fa0]/20 px-4 py-3">
        <div className="flex items-center gap-2 flex-none">
          <span className="text-[#c9a84c] text-base leading-none">✦</span>
          <span className="text-sm font-semibold text-[#c9a84c] tracking-wide">Aradhana</span>
        </div>
        <span className="text-[11px] text-slate-600 truncate min-w-0 flex-1">
          {birthDetails.place} · {birthDetails.date}
        </span>
        <button
          onClick={startNewReading}
          title="Clear session and start over"
          className="flex-none text-[11px] text-slate-500 hover:text-slate-200 border border-slate-700/50 hover:border-slate-500 rounded-md px-2.5 py-1 transition-colors whitespace-nowrap"
        >
          New reading
        </button>
      </header>

      {/* Chart highlight strip */}
      {chartData && (() => {
        const planets = chartData.planets as Record<string, { sign: string }> | undefined;
        const sun = planets?.Sun?.sign;
        const moon = planets?.Moon?.sign;
        const rising = (chartData.ascendant as { sign: string } | undefined)?.sign;
        const parts = [
          sun && `Sun in ${sun}`,
          moon && `Moon in ${moon}`,
          rising && `Rising in ${rising}`,
        ].filter(Boolean);
        if (parts.length === 0) return null;
        return (
          <div className="flex-none border-b border-[#7c6fa0]/10 px-4 py-1.5 text-center">
            <span className="text-[11px] text-slate-600 tracking-widest uppercase">
              {parts.join(" · ")}
            </span>
          </div>
        );
      })()}

      {/* Main content */}
      <div className="flex-1 flex flex-col min-h-0 w-full max-w-2xl mx-auto">
        <div className="flex-1 min-h-0">
          <ChatWindow
            messages={messages}
            isLoading={isLoading}
            onSendMessage={(text) => sendMessage(text, birthDetails)}
            toolCalls={activeToolCalls}
            error={chatError}
            onRetry={handleRetry}
            hasChart={!!chartData}
          />
        </div>

        {chartData && (
          <div className="flex-none max-h-64 overflow-y-auto border-t border-[#7c6fa0]/20 bg-[#0b0b16]">
            <ChartDisplay chartData={chartData} />
          </div>
        )}
      </div>
    </div>
  );
}
