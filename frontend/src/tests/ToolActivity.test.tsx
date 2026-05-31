import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import ToolActivity from "../components/ToolActivity";
import type { ToolCall } from "../types";

const pending = (name: string): ToolCall => ({
  name,
  input: {},
  status: "pending",
});
const done = (name: string): ToolCall => ({
  name,
  input: {},
  status: "done",
});

describe("ToolActivity", () => {
  it("renders nothing when toolCalls array is empty", () => {
    const { container } = render(<ToolActivity toolCalls={[]} />);
    expect(container.firstChild).toBeNull();
  });

  it("shows 'Locating place…' for pending geocode_place", () => {
    render(<ToolActivity toolCalls={[pending("geocode_place")]} />);
    expect(screen.getByText("Locating place…")).toBeInTheDocument();
  });

  it("shows 'Computing birth chart…' for pending compute_birth_chart", () => {
    render(<ToolActivity toolCalls={[pending("compute_birth_chart")]} />);
    expect(screen.getByText("Computing birth chart…")).toBeInTheDocument();
  });

  it("shows 'Checking today's transits…' for pending get_daily_transits", () => {
    render(<ToolActivity toolCalls={[pending("get_daily_transits")]} />);
    expect(screen.getByText("Checking today's transits…")).toBeInTheDocument();
  });

  it("shows 'Searching astrology knowledge…' for pending knowledge_lookup", () => {
    render(<ToolActivity toolCalls={[pending("knowledge_lookup")]} />);
    expect(screen.getByText("Searching astrology knowledge…")).toBeInTheDocument();
  });

  it("does not show completed (done) tools", () => {
    const { container } = render(
      <ToolActivity toolCalls={[done("geocode_place"), done("compute_birth_chart")]} />,
    );
    expect(container.firstChild).toBeNull();
  });

  it("shows pending but not done when mixed", () => {
    render(
      <ToolActivity
        toolCalls={[done("geocode_place"), pending("compute_birth_chart")]}
      />,
    );
    expect(screen.queryByText("Locating place…")).toBeNull();
    expect(screen.getByText("Computing birth chart…")).toBeInTheDocument();
  });
});
