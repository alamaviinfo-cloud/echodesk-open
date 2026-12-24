/**
 * Team colour classes. Every class is spelled out in full so Tailwind's
 * scanner generates it — classes built at runtime (`bg-${color}-100/40`)
 * never make it into the stylesheet.
 */
export const TEAM_COLORS = ["rose", "sky", "emerald", "amber", "violet", "indigo", "teal", "cyan", "slate", "stone"] as const;
export type TeamColor = (typeof TEAM_COLORS)[number];

interface TeamColorClasses {
  /** Chip / badge: light background + dark text. */
  badge: string;
  /** Tinted header strip of a team card. */
  header: string;
  /** Small solid dot. */
  dot: string;
}

const CLASSES: Record<TeamColor, TeamColorClasses> = {
  rose: { badge: "bg-rose-100 text-rose-700", header: "bg-rose-100/40", dot: "bg-rose-500" },
  sky: { badge: "bg-sky-100 text-sky-700", header: "bg-sky-100/40", dot: "bg-sky-500" },
  emerald: { badge: "bg-emerald-100 text-emerald-700", header: "bg-emerald-100/40", dot: "bg-emerald-500" },
  amber: { badge: "bg-amber-100 text-amber-700", header: "bg-amber-100/40", dot: "bg-amber-500" },
  violet: { badge: "bg-violet-100 text-violet-700", header: "bg-violet-100/40", dot: "bg-violet-500" },
  indigo: { badge: "bg-indigo-100 text-indigo-700", header: "bg-indigo-100/40", dot: "bg-indigo-500" },
  teal: { badge: "bg-teal-100 text-teal-700", header: "bg-teal-100/40", dot: "bg-teal-500" },
  cyan: { badge: "bg-cyan-100 text-cyan-700", header: "bg-cyan-100/40", dot: "bg-cyan-500" },
  slate: { badge: "bg-slate-100 text-slate-700", header: "bg-slate-100/40", dot: "bg-slate-500" },
  stone: { badge: "bg-stone-100 text-stone-700", header: "bg-stone-100/40", dot: "bg-stone-500" },
};

function isTeamColor(color: string): color is TeamColor {
  return (TEAM_COLORS as readonly string[]).includes(color);
}

/** Classes for a team colour; unknown colours fall back to slate. */
export function teamColorClasses(color: string | null | undefined): TeamColorClasses {
  return CLASSES[color && isTeamColor(color) ? color : "slate"];
}
