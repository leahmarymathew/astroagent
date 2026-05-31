import { Fragment, useState } from "react";

interface PlanetEntry {
  sign: string;
  degree: number;
  house: number;
}

interface Props {
  chartData: Record<string, unknown>;
}

const SIGN_GLYPHS: Record<string, string> = {
  Aries: "♈", Taurus: "♉", Gemini: "♊", Cancer: "♋",
  Leo: "♌", Virgo: "♍", Libra: "♎", Scorpio: "♏",
  Sagittarius: "♐", Capricorn: "♑", Aquarius: "♒", Pisces: "♓",
};

const PLANET_GROUPS: { label: string; planets: string[]; size: "lg" | "md" | "sm" }[] = [
  { label: "LUMINARIES", planets: ["Sun", "Moon"], size: "lg" },
  { label: "PERSONAL PLANETS", planets: ["Mercury", "Venus", "Mars"], size: "md" },
  { label: "SOCIAL PLANETS", planets: ["Jupiter", "Saturn"], size: "md" },
  { label: "OUTER PLANETS", planets: ["Uranus", "Neptune", "Pluto"], size: "sm" },
];

export default function ChartDisplay({ chartData }: Props) {
  const [collapsed, setCollapsed] = useState(false);

  if (!chartData || Object.keys(chartData).length === 0) return null;

  const planets = chartData.planets as Record<string, PlanetEntry> | undefined;
  const ascendant = chartData.ascendant as { sign: string; degree: number } | undefined;
  const midheaven = chartData.midheaven as { sign: string; degree: number } | undefined;

  if (!planets) return null;

  const sizeClass = {
    lg: "text-white font-semibold",
    md: "text-slate-200",
    sm: "text-slate-500",
  };

  return (
    <div className="border-t border-[#7c6fa0]/20">
      <button
        onClick={() => setCollapsed((v) => !v)}
        className="w-full flex items-center justify-between px-4 py-3 text-left hover:bg-[#13132a]/50 transition-colors"
      >
        <span className="flex items-center gap-2 text-sm font-semibold text-[#c9a84c]">
          <span>✦</span> Natal Chart Positions
        </span>
        <span className="text-slate-500 text-xs">{collapsed ? "show ▾" : "hide ▴"}</span>
      </button>

      {!collapsed && (
        <div className="px-4 pb-3 overflow-x-auto">
          <table className="w-full min-w-[300px]">
            <thead>
              <tr className="border-b border-[#7c6fa0]/20">
                <th className="text-left px-2 py-1 text-[10px] text-slate-600 font-medium tracking-wider uppercase">Planet</th>
                <th className="text-left px-2 py-1 text-[10px] text-slate-600 font-medium tracking-wider uppercase">Sign</th>
                <th className="text-left px-2 py-1 text-[10px] text-slate-600 font-medium tracking-wider uppercase">Degree</th>
                <th className="text-left px-2 py-1 text-[10px] text-slate-600 font-medium tracking-wider uppercase">House</th>
              </tr>
            </thead>
            <tbody>
              {/* Luminaries group: Sun, Moon, Ascendant */}
              {PLANET_GROUPS.map((group) => {
                const groupPlanets = group.planets.filter((p) => p in planets);
                if (groupPlanets.length === 0) return null;
                return (
                  <Fragment key={group.label}>
                    <tr>
                      <td
                        colSpan={4}
                        className="px-2 pt-2.5 pb-0.5 text-[9px] tracking-widest uppercase text-slate-600 font-semibold"
                      >
                        {group.label}
                      </td>
                    </tr>
                    {groupPlanets.map((name) => {
                      const data = planets[name];
                      return (
                        <tr key={name} className="border-b border-[#7c6fa0]/8">
                          <td className={`px-2 py-1 text-xs ${sizeClass[group.size]}`}>{name}</td>
                          <td className="px-2 py-1 text-xs text-[#7c6fa0]">
                            {SIGN_GLYPHS[data.sign] ?? ""} {data.sign}
                          </td>
                          <td className="px-2 py-1 text-xs text-slate-500">{data.degree.toFixed(1)}°</td>
                          <td className="px-2 py-1 text-xs text-slate-500">{data.house}</td>
                        </tr>
                      );
                    })}
                    {/* Ascendant appended after Luminaries group */}
                    {group.label === "LUMINARIES" && ascendant && (
                      <tr key="Ascendant" className="border-b border-[#7c6fa0]/8">
                        <td className="px-2 py-1 text-xs text-[#c9a84c] font-semibold">Ascendant</td>
                        <td className="px-2 py-1 text-xs text-[#7c6fa0]">
                          {SIGN_GLYPHS[ascendant.sign] ?? ""} {ascendant.sign}
                        </td>
                        <td className="px-2 py-1 text-xs text-slate-500">{ascendant.degree.toFixed(1)}°</td>
                        <td className="px-2 py-1 text-xs text-slate-500">—</td>
                      </tr>
                    )}
                  </Fragment>
                );
              })}
              {midheaven && (
                <>
                  <tr>
                    <td
                      colSpan={4}
                      className="px-2 pt-2.5 pb-0.5 text-[9px] tracking-widest uppercase text-slate-600 font-semibold"
                    >
                      Midheaven
                    </td>
                  </tr>
                  <tr>
                    <td className="px-2 py-1 text-xs text-[#c9a84c] font-semibold">MC</td>
                    <td className="px-2 py-1 text-xs text-[#7c6fa0]">
                      {SIGN_GLYPHS[midheaven.sign] ?? ""} {midheaven.sign}
                    </td>
                    <td className="px-2 py-1 text-xs text-slate-500">{midheaven.degree.toFixed(1)}°</td>
                    <td className="px-2 py-1 text-xs text-slate-500">—</td>
                  </tr>
                </>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
