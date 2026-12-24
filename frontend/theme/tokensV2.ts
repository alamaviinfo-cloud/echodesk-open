/**
 * Design system v2 tokens, for new code only. Every name carries `v2` so the existing tokens and
 * classes stay untouched. Colours read the `--v2-*` variables in `app/assets/css/appearance.css` (light, dark on
 * screen, paper); the scales below are the only sizes new code should reach for.
 *
 *   colours   bg-v2-canvas / bg-v2-surface / bg-v2-subtle, text-v2-strong / text-v2-text / text-v2-muted,
 *             border-v2-border / border-v2-border-strong, bg-v2-brand + text-v2-on-brand, text-v2-brand-text,
 *             bg-v2-brand-soft, status families text-v2-<family> / bg-v2-<family>-surface / border-v2-<family>-border
 *   type      text-v2-caption 12 · text-v2-body-sm 13 · text-v2-body 14 · text-v2-title-sm 16 · text-v2-title 20 ·
 *             text-v2-display 24; font-v2-regular (400) and font-v2-strong (600)
 *   spacing   v2-4 · v2-8 · v2-12 · v2-16 · v2-24 · v2-32 (px: p-v2-16, gap-v2-8, …)
 *   radius    rounded-v2-sm 6 · rounded-v2-md 10 · rounded-v2-lg 16 (rounded-full only for avatars and pills)
 *   shadow    shadow-v2-raised (cards: a hairline, they separate by border) · shadow-v2-overlay (menus, dialogs)
 */
const color = (name: string) => `rgb(var(--v2-${name}) / <alpha-value>)`;

export const STATUS_FAMILIES = ["draft", "waiting", "active", "done", "problem", "closed", "brand"] as const;

const statusColors = Object.fromEntries(STATUS_FAMILIES.map((family) => {
  // The brand family's variables are `--v2-brand-status-*`, so they never clash with the brand role.
  const prefix = family === "brand" ? "brand-status" : family;
  return [family === "brand" ? "brand-status" : family, {
    DEFAULT: color(`${prefix}-text`),
    surface: color(`${prefix}-surface`),
    border: color(`${prefix}-border`),
  }];
}));

export const v2Colors = {
  canvas: color("canvas"),
  surface: color("surface"),
  subtle: color("subtle"),
  strong: color("text-strong"),
  text: color("text"),
  muted: color("text-muted"),
  border: color("border"),
  "border-strong": color("border-strong"),
  brand: color("brand"),
  "brand-text": color("brand-text"),
  "brand-soft": color("brand-soft"),
  "on-brand": color("on-brand"),
  ...statusColors,
};

/** Each size reads a variable (`--v2-type-<name>`, `--v2-leading-<name>`) that only the glass design sets; the value here is the fallback. */
const size = (name: string, px: number, leading: number) => [`var(--v2-type-${name}, ${px}px)`, { lineHeight: `var(--v2-leading-${name}, ${leading}px)` }] as const;

export const v2FontSize = {
  "v2-caption": size("caption", 12, 16),
  "v2-body-sm": size("body-sm", 13, 20),
  "v2-body": size("body", 14, 22),
  "v2-title-sm": size("title-sm", 16, 24),
  "v2-title": size("title", 20, 28),
  "v2-display": size("display", 24, 32),
} as const;

export const v2FontWeight = { "v2-regular": "400", "v2-strong": "600" } as const;

export const v2Spacing = { "v2-4": "4px", "v2-8": "8px", "v2-12": "12px", "v2-16": "16px", "v2-24": "24px", "v2-32": "32px" } as const;

// Radius and shadow read the glass design's variables too, with the v2 value as fallback.
export const v2Radius = { "v2-sm": "var(--v2-radius-sm, 6px)", "v2-md": "var(--v2-radius-md, 10px)", "v2-lg": "var(--v2-radius-lg, 16px)" } as const;

export const v2Shadow = {
  "v2-raised": "var(--v2-shadow-raised, 0 1px 2px 0 rgb(15 23 42 / 0.04))",
  "v2-overlay": "var(--v2-shadow-overlay, 0 12px 32px -8px rgb(15 23 42 / 0.18), 0 2px 6px -2px rgb(15 23 42 / 0.08))",
} as const;

/**
 * Breakpoints, the one source for Tailwind's `screens` and for `useMediaQuery` through
 * `app/utils/breakpoints.ts`. Below `md` = phone layout (cards, desktop-only note); below `lg` = mobile shell.
 * Same values as Tailwind's defaults, so no `sm:`/`md:`/`lg:` class changes meaning.
 */
export const V2_BREAKPOINTS = { sm: 640, md: 768, lg: 1024, xl: 1280, "2xl": 1536 } as const;

export const v2Screens = Object.fromEntries(
  Object.entries(V2_BREAKPOINTS).map(([name, px]) => [name, `${px}px`]),
) as Record<keyof typeof V2_BREAKPOINTS, string>;
