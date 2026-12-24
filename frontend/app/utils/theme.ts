/**
 * Tenant brand color → the `--theme-primary-*` scale in `assets/css/tailwind.css`.
 *
 * The chosen color becomes the 600 shade (buttons, the active menu item: white text on it),
 * darkened just enough to keep white text readable (WCAG AA, 4.5:1). Lighter shades are
 * tints towards white, darker ones shades towards black.
 */

export type Rgb = [number, number, number];
export const THEME_SHADES = [50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950] as const;
export type ThemeShade = (typeof THEME_SHADES)[number];

const WHITE: Rgb = [255, 255, 255];
const BLACK: Rgb = [0, 0, 0];
export const MIN_TEXT_CONTRAST = 4.5;

// How far each shade moves from the 600 anchor: towards white (lighter) or black (darker).
const TINTS: Partial<Record<ThemeShade, number>> = { 50: 0.94, 100: 0.88, 200: 0.76, 300: 0.6, 400: 0.4, 500: 0.18 };
const SHADES: Partial<Record<ThemeShade, number>> = { 700: 0.15, 800: 0.3, 900: 0.42, 950: 0.62 };

/** A few on-brand choices offered next to the custom picker; all pass the contrast check. */
export const COLOR_PRESETS = ["#4F46E5", "#0F766E", "#047857", "#B45309", "#BE123C", "#7C3AED", "#0369A1", "#334155"];

export function parseHex(hex: string): Rgb | null {
  const match = /^#([0-9a-f]{6})$/i.exec(hex.trim());
  if (!match) return null;
  const value = parseInt(match[1]!, 16);
  return [(value >> 16) & 255, (value >> 8) & 255, value & 255];
}

export function toHex(rgb: Rgb): string {
  return `#${rgb.map((c) => Math.round(c).toString(16).padStart(2, "0")).join("")}`.toUpperCase();
}

function mix(from: Rgb, to: Rgb, amount: number): Rgb {
  return from.map((c, i) => Math.round(c + (to[i]! - c) * amount)) as Rgb;
}

function channel(c: number): number {
  const s = c / 255;
  return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

export function relativeLuminance([r, g, b]: Rgb): number {
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

export function contrastRatio(a: Rgb, b: Rgb): number {
  const [hi, lo] = [relativeLuminance(a), relativeLuminance(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}

/** The color itself when white text on it is readable, else the first darker step that is. */
export function readableAnchor(rgb: Rgb): { rgb: Rgb; adjusted: boolean } {
  let anchor = rgb;
  let steps = 0;
  while (contrastRatio(anchor, WHITE) < MIN_TEXT_CONTRAST && steps < 40) {
    anchor = mix(rgb, BLACK, (steps += 1) * 0.025);
  }
  return { rgb: anchor, adjusted: steps > 0 };
}

export function themeScale(hex: string): Record<ThemeShade, Rgb> | null {
  const rgb = parseHex(hex);
  if (!rgb) return null;
  const anchor = readableAnchor(rgb).rgb;
  const scale = {} as Record<ThemeShade, Rgb>;
  for (const shade of THEME_SHADES) {
    const tint = TINTS[shade];
    const darken = SHADES[shade];
    scale[shade] = tint !== undefined ? mix(anchor, WHITE, tint) : darken !== undefined ? mix(anchor, BLACK, darken) : anchor;
  }
  return scale;
}

/** "h s% l%" as the shadcn-style `--primary` / `--ring` tokens expect. */
export function toHslTriplet([r, g, b]: Rgb): string {
  const [rn, gn, bn] = [r / 255, g / 255, b / 255];
  const max = Math.max(rn, gn, bn);
  const min = Math.min(rn, gn, bn);
  const l = (max + min) / 2;
  const d = max - min;
  let h = 0;
  let s = 0;
  if (d) {
    s = d / (1 - Math.abs(2 * l - 1));
    if (max === rn) h = ((gn - bn) / d) % 6;
    else if (max === gn) h = (bn - rn) / d + 2;
    else h = (rn - gn) / d + 4;
    h = Math.round(h * 60);
    if (h < 0) h += 360;
  }
  return `${h} ${Math.round(s * 100)}% ${Math.round(l * 100)}%`;
}

/** The dark theme's card surface; dark tints of a colour mix its 400 shade into it. */
export const DARK_SURFACE: Rgb = [18, 29, 47];
const DARK_RAISED: Rgb = [27, 41, 64];
const DARK_TINTS = [0.09, 0.16, 0.24, 0.32] as const;

/** Surface steps 0–3 (`bg-*-50…300` in dark) or a soft border, as a tint of `c400` over the dark surface. */
export function darkTint(c400: Rgb, step: number | "border"): Rgb {
  return mix(DARK_SURFACE, c400, step === "border" ? 0.55 : DARK_TINTS[step]!);
}

/** The anchor lightened until text reaches AA on every given dark surface. */
export function surfaceText(anchor: Rgb, surfaces: Rgb[]): Rgb {
  for (let step = 0; step <= 100; step++) {
    const candidate = mix(anchor, WHITE, step / 100);
    if (surfaces.every((surface) => contrastRatio(candidate, surface) >= MIN_TEXT_CONTRAST)) return candidate;
  }
  return WHITE;
}

const BRAND_DARK = ["--brand-dark-text", "--brand-dark-ring", "--brand-dark-soft", ...[50, 100, 200, 300].map((shade) => `--brand-dark-surface-${shade}`)];
const TOKEN_NAMES = [...THEME_SHADES.map((shade) => `--theme-primary-${shade}`), "--primary", ...BRAND_DARK];

/**
 * Sets the tenant's scale on `<html>`, or clears it (back to the stylesheet's default). Only mode-independent
 * values go inline: the stylesheet picks the `--brand-dark-*` helpers for dark screens, so print and paper keep
 * the light brand.
 */
export function applyThemeColor(root: HTMLElement, hex: string | null | undefined): void {
  const scale = hex ? themeScale(hex) : null;
  if (!scale) {
    for (const name of TOKEN_NAMES) root.style.removeProperty(name);
    return;
  }
  for (const shade of THEME_SHADES) root.style.setProperty(`--theme-primary-${shade}`, scale[shade].join(" "));
  root.style.setProperty("--primary", toHslTriplet(scale[600]));
  const surfaces = DARK_TINTS.map((_, step) => darkTint(scale[400], step));
  surfaces.forEach((value, index) => root.style.setProperty(`--brand-dark-surface-${[50, 100, 200, 300][index]}`, value.join(" ")));
  const text = surfaceText(scale[600], [DARK_SURFACE, DARK_RAISED, ...surfaces]);
  root.style.setProperty("--brand-dark-text", text.join(" "));
  root.style.setProperty("--brand-dark-ring", toHslTriplet(text));
  root.style.setProperty("--brand-dark-soft", darkTint(scale[400], "border").join(" "));
}
