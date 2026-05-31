import { describe, it, expect, vi } from "vitest";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import BirthForm from "../components/BirthForm";

// Suppress console errors from React during tests
beforeEach(() => {
  vi.spyOn(console, "error").mockImplementation(() => {});
});
afterEach(() => {
  vi.restoreAllMocks();
});

describe("BirthForm", () => {
  it("renders without crashing", () => {
    render(<BirthForm onSubmit={() => {}} />);
    // The heading contains the exact text "✦ Your Birth Details"
    expect(screen.getByText(/Begin your reading with Aradhana/i)).toBeInTheDocument();
  });

  it("shows date, time, and place fields", () => {
    render(<BirthForm onSubmit={() => {}} />);
    expect(screen.getByLabelText(/Date of Birth/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Time of Birth/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Place of Birth/i)).toBeInTheDocument();
  });

  it("shows validation error when place is empty on submit", async () => {
    const user = userEvent.setup();
    render(<BirthForm onSubmit={() => {}} />);

    // Fill only the date (required) and leave place empty
    const dateInput = screen.getByLabelText(/Date of Birth/i);
    await user.type(dateInput, "1990-06-15");

    const submitBtn = screen.getByRole("button", { name: /Begin Reading/i });
    await user.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText(/Place of birth is required/i)).toBeInTheDocument();
    });
  });

  it("shows validation error for a future birth date", async () => {
    const user = userEvent.setup();
    render(<BirthForm onSubmit={() => {}} />);

    const dateInput = screen.getByLabelText(/Date of Birth/i);
    fireEvent.change(dateInput, { target: { value: "2099-01-01" } });

    const placeInput = screen.getByLabelText(/Place of Birth/i);
    await user.type(placeInput, "Chennai");

    const submitBtn = screen.getByRole("button", { name: /Begin Reading/i });
    await user.click(submitBtn);

    await waitFor(() => {
      expect(
        screen.getByText(/Birth date cannot be in the future/i),
      ).toBeInTheDocument();
    });
  });

  it("calls onSubmit with correct BirthDetails on valid submission", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<BirthForm onSubmit={onSubmit} />);

    const dateInput = screen.getByLabelText(/Date of Birth/i);
    fireEvent.change(dateInput, { target: { value: "1995-08-10" } });

    const timeInput = screen.getByLabelText(/Time of Birth/i);
    fireEvent.change(timeInput, { target: { value: "07:45" } });

    const placeInput = screen.getByLabelText(/Place of Birth/i);
    await user.type(placeInput, "Chennai");

    const submitBtn = screen.getByRole("button", { name: /Begin Reading/i });
    await user.click(submitBtn);

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledTimes(1);
    });

    const callArg = onSubmit.mock.calls[0][0];
    expect(callArg.date).toBe("1995-08-10");
    expect(callArg.time).toBe("07:45");
    expect(callArg.place).toBe("Chennai");
  });

  it("shows the privacy note", () => {
    render(<BirthForm onSubmit={() => {}} />);
    expect(
      screen.getByText(/Your birth details are used only to compute your chart/i),
    ).toBeInTheDocument();
  });
});
