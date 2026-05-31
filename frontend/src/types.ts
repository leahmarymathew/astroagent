export interface BirthDetails {
  date: string;
  time: string;
  place: string;
}

export interface ToolCall {
  name: string;
  input: Record<string, unknown>;
  result?: string;
  status: "pending" | "done" | "error";
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  toolCalls?: ToolCall[];
}

export interface SSEEvent {
  type: "token" | "tool_call" | "tool_result" | "done" | "error";
  content?: string;
  name?: string;
  input?: Record<string, unknown>;
}
