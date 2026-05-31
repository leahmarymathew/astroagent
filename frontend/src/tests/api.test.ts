import { describe, it, expect, vi, afterEach } from "vitest";
import { streamChat } from "../api";

// ── helpers ──────────────────────────────────────────────────────────

type SSEPayload = Record<string, unknown>;

function makeStream(events: SSEPayload[]): ReadableStream<Uint8Array> {
  const lines = events
    .map((e) => `data: ${JSON.stringify(e)}\n\n`)
    .join("");
  const encoder = new TextEncoder();
  return new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(encoder.encode(lines));
      controller.close();
    },
  });
}

function mockFetch(events: SSEPayload[], ok = true, status = 200) {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok,
      status,
      body: makeStream(events),
    }),
  );
}

async function collect<T>(
  gen: AsyncGenerator<T>,
): Promise<T[]> {
  const out: T[] = [];
  for await (const evt of gen) out.push(evt);
  return out;
}

// ── tests ─────────────────────────────────────────────────────────────

describe("api.ts — streamChat()", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("yields token events correctly", async () => {
    mockFetch([
      { type: "token", content: "Hello" },
      { type: "token", content: " World" },
      { type: "done" },
    ]);
    const events = await collect(streamChat("hi", "sess-1"));
    const tokens = events.filter((e) => e.type === "token");
    expect(tokens).toHaveLength(2);
    expect(tokens[0].content).toBe("Hello");
    expect(tokens[1].content).toBe(" World");
  });

  it("yields tool_call events correctly", async () => {
    mockFetch([
      { type: "token", content: "Computing…" },
      { type: "tool_call", name: "geocode_place", input: { place: "Mumbai" } },
      { type: "done" },
    ]);
    const events = await collect(streamChat("chart", "sess-2"));
    const toolCalls = events.filter((e) => e.type === "tool_call");
    expect(toolCalls).toHaveLength(1);
    expect(toolCalls[0].name).toBe("geocode_place");
  });

  it("stops after done event", async () => {
    mockFetch([
      { type: "token", content: "First" },
      { type: "done" },
      { type: "token", content: "Should not appear" },
    ]);
    const events = await collect(streamChat("hi", "sess-3"));
    const after = events.findIndex((e) => e.type === "done");
    expect(after).toBeGreaterThanOrEqual(0);
    // Nothing should come after done in our collected events
    const tokenAfterDone = events
      .slice(after + 1)
      .find((e) => e.type === "token");
    expect(tokenAfterDone).toBeUndefined();
  });

  it("handles network error gracefully without throwing", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new Error("Network failure")),
    );
    const events = await collect(streamChat("hi", "sess-4"));
    expect(events.length).toBeGreaterThanOrEqual(1);
    const errEvt = events.find((e) => e.type === "error");
    expect(errEvt).toBeDefined();
    expect(String(errEvt?.content ?? "")).toMatch(/server|reach|network/i);
  });

  it("yields error event on non-ok response", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 500,
        body: null,
      }),
    );
    const events = await collect(streamChat("hi", "sess-5"));
    const errEvt = events.find((e) => e.type === "error");
    expect(errEvt).toBeDefined();
    expect(String(errEvt?.content ?? "")).toMatch(/500|error/i);
  });
});
