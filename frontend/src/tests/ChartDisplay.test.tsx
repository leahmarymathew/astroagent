import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import ChartDisplay from "../components/ChartDisplay";

const validChartData = {
  planets: {
    Sun:     { sign: "Gemini",    degree: 24.5, house: 1 },
    Moon:    { sign: "Scorpio",   degree: 12.3, house: 7 },
    Mercury: { sign: "Cancer",    degree: 3.8,  house: 2 },
    Venus:   { sign: "Taurus",    degree: 18.1, house: 12 },
    Mars:    { sign: "Leo",       degree: 7.0,  house: 4 },
    Jupiter: { sign: "Cancer",    degree: 29.9, house: 3 },
    Saturn:  { sign: "Capricorn", degree: 21.5, house: 9 },
    Uranus:  { sign: "Capricorn", degree: 9.2,  house: 8 },
    Neptune: { sign: "Capricorn", degree: 13.7, house: 8 },
    Pluto:   { sign: "Scorpio",   degree: 15.4, house: 6 },
  },
  ascendant: { sign: "Taurus", degree: 5.2 },
  midheaven: { sign: "Capricorn", degree: 17.8 },
  houses: { "1": 35.2, "2": 65.0, "3": 95.0, "4": 125.0, "5": 155.0, "6": 185.0,
            "7": 215.2, "8": 245.0, "9": 275.0, "10": 305.0, "11": 335.0, "12": 5.0 },
};

describe("ChartDisplay", () => {
  it("renders nothing when chartData is null", () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const { container } = render(<ChartDisplay chartData={null as any} />);
    expect(container.firstChild).toBeNull();
  });

  it("renders nothing when chartData is empty object", () => {
    const { container } = render(<ChartDisplay chartData={{}} />);
    expect(container.firstChild).toBeNull();
  });

  it("renders a table when given valid chart_data", () => {
    render(<ChartDisplay chartData={validChartData} />);
    expect(screen.getByRole("table")).toBeInTheDocument();
  });

  it("table contains Sun, Moon, and Mercury row labels", () => {
    render(<ChartDisplay chartData={validChartData} />);
    expect(screen.getByText("Sun")).toBeInTheDocument();
    expect(screen.getByText("Moon")).toBeInTheDocument();
    expect(screen.getByText("Mercury")).toBeInTheDocument();
  });

  it("each planet row shows its sign", () => {
    render(<ChartDisplay chartData={validChartData} />);
    // Gemini is Sun's sign
    expect(screen.getAllByText(/Gemini/i).length).toBeGreaterThanOrEqual(1);
    // Scorpio is Moon's sign
    expect(screen.getAllByText(/Scorpio/i).length).toBeGreaterThanOrEqual(1);
  });

  it("each planet row shows the house number", () => {
    render(<ChartDisplay chartData={validChartData} />);
    // Sun is in house 1 — the cell value "1" should be present
    const cells = screen.getAllByRole("cell");
    const cellTexts = cells.map((c) => c.textContent);
    expect(cellTexts).toContain("1");
    expect(cellTexts).toContain("7");
  });
});
