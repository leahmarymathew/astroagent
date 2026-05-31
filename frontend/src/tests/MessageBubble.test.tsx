import { describe, it, expect } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import MessageBubble from "../components/MessageBubble";
import type { Message } from "../types";

const userMsg: Message = {
  id: "u1",
  role: "user",
  content: "Hello, what is my chart?",
};

const assistantMsg: Message = {
  id: "a1",
  role: "assistant",
  content: "Your Sun is in Gemini.\nYour Moon is in Scorpio.",
};

const msgWithTools: Message = {
  id: "a2",
  role: "assistant",
  content: "Here is your chart reading.",
  toolCalls: [
    { name: "geocode_place", input: { place: "Mumbai" }, status: "done" },
    { name: "compute_birth_chart", input: {}, status: "done" },
  ],
};

describe("MessageBubble", () => {
  it("user message renders right-aligned", () => {
    const { container } = render(<MessageBubble message={userMsg} />);
    const wrapper = container.firstElementChild as HTMLElement;
    expect(wrapper.className).toMatch(/justify-end/);
  });

  it("assistant message renders left-aligned", () => {
    const { container } = render(<MessageBubble message={assistantMsg} />);
    const wrapper = container.firstElementChild as HTMLElement;
    expect(wrapper.className).toMatch(/justify-start/);
  });

  it("newlines in content render as line breaks", () => {
    const { container } = render(<MessageBubble message={assistantMsg} />);
    const brs = container.querySelectorAll("br");
    expect(brs.length).toBeGreaterThanOrEqual(1);
  });

  it("shows 'Show tool calls' button when toolCalls prop is present", () => {
    render(<MessageBubble message={msgWithTools} />);
    expect(screen.getByText(/Show tool calls/i)).toBeInTheDocument();
  });

  it("clicking 'Show tool calls' expands and shows tool names", () => {
    render(<MessageBubble message={msgWithTools} />);
    const btn = screen.getByText(/Show tool calls/i);
    fireEvent.click(btn);
    expect(screen.getByText("geocode_place")).toBeInTheDocument();
    expect(screen.getByText("compute_birth_chart")).toBeInTheDocument();
  });

  it("no tool calls button when toolCalls is absent", () => {
    render(<MessageBubble message={userMsg} />);
    expect(screen.queryByText(/tool calls/i)).toBeNull();
  });
});
