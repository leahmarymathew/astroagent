import type { BirthDetails, SSEEvent } from "./types";

// In dev, Vite proxies /api → http://localhost:8000 (stripping the /api prefix).
// Override with VITE_API_URL for non-proxied environments.
const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "/api";

export async function* streamChat(
  message: string,
  sessionId: string,
  birthDetails?: BirthDetails,
): AsyncGenerator<SSEEvent> {
  let response: Response;
  try {
    response = await fetch(`${BASE}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        session_id: sessionId,
        birth_details: birthDetails ?? undefined,
      }),
    });
  } catch {
    yield { type: "error", content: "Could not reach the server. Is the backend running?" };
    return;
  }

  if (!response.ok) {
    yield { type: "error", content: `Server error: ${response.status}` };
    return;
  }

  const reader = response.body?.getReader();
  if (!reader) {
    yield { type: "error", content: "No response body from server." };
    return;
  }

  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";

      for (const line of lines) {
        if (!line.startsWith("data: ")) continue;
        const raw = line.slice(6).trim();
        if (!raw) continue;
        try {
          const parsed = JSON.parse(raw) as SSEEvent;
          console.log("[SSE]", parsed);
          yield parsed;
          if (parsed.type === "done") return;
        } catch {
          // skip malformed event
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

export async function getChart(
  sessionId: string,
): Promise<Record<string, unknown> | null> {
  try {
    const res = await fetch(`${BASE}/chart/${sessionId}`);
    if (res.status === 404) return null;
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}
