/**
 * The glass design's accent-derived colours, computed from the tenant's brand so per-org colours keep working.
 *
 * The accent is mixed into near-neutral greys, as CSS would with `color-mix(in oklch, …)`. The v2 role variables
 * are RGB triplets (Tailwind's `rgb(var(--v2-x) / <alpha>)`), which CSS cannot compute from a colour, so the same
 * mixes are done here and set inline on `<html>` as `--cam-light-<role>` / `--cam-dark-<role>`; `cam.css` picks
 * the set for the active theme. Text and strong borders are then nudged until they meet AA (4.5:1, 3:1) on every
 * glass surface, whatever the tenant colour.
 */
import { contrastRatio, themeScale, type Rgb } from "~/utils/theme";

type Oklch = [number, number, number];

export const CAM_ROLES = [
  "canvas", "sheet", "raised", "subtle", "hover", "skeleton",
  "text-strong", "text", "text-muted", "border", "border-strong", "brand-text", "brand-soft",
] as const;
export type CamRole = (typeof CAM_ROLES)[number];
export type CamRoles = Record<CamRole, Rgb>;

const toLinear = (c: number) => { const s = c / 255; return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; };
const toGamma = (c: number) => 255 * (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055);

export function rgbToOklch(rgb: Rgb): Oklch {
  const [r, g, b] = rgb.map(toLinear) as Rgb;
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const L = 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s;
  const A = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  const B = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  return [L, Math.hypot(A, B), (Math.atan2(B, A) * 180 / Math.PI + 360) % 360];
}

export function oklchToRgb([L, C, H]: Oklch): Rgb {
  const A = C * Math.cos(H * Math.PI / 180);
  const B = C * Math.sin(H * Math.PI / 180);
  const l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3;
  const m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3;
  const s = (L - 0.0894841775 * A - 1.291485548 * B) ** 3;
  const linear = [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
  return linear.map((c) => Math.round(Math.min(255, Math.max(0, toGamma(Math.min(1, Math.max(0, c))))))) as Rgb;
}

const hex = (value: string): Rgb => [1, 3, 5].map((i) => parseInt(value.slice(i, i + 2), 16)) as Rgb;

/**
 * `color-mix(in oklch, accent amount, base)`, except that a near-neutral base takes the accent's hue: the
 * base greys lean green (they were tuned for its teal), and CSS would keep that lean for every tenant.
 */
export function mixAccent(accent: Rgb, amount: number, base: Rgb | string): Rgb {
  const [La, Ca, Ha] = rgbToOklch(accent);
  const [Lb, Cb, Hb] = rgbToOklch(typeof base === "string" ? hex(base) : base);
  let hue = Ha;
  if (Cb >= 0.02) {
    const delta = ((Ha - Hb + 540) % 360) - 180;
    hue = (Hb + delta * amount + 360) % 360;
  }
  return oklchToRgb([Lb + (La - Lb) * amount, Cb + (Ca - Cb) * amount, hue]);
}

/** The colour moved towards black (`dir` -1) or white (+1) in OKLCH lightness until it reaches `ratio` on every surface. */
function reach(color: Rgb, surfaces: Rgb[], ratio: number, dir: 1 | -1): Rgb {
  const [L, C, H] = rgbToOklch(color);
  for (let step = 0; step <= 100; step++) {
    const candidate = oklchToRgb([Math.min(1, Math.max(0, L + dir * step * 0.01)), C, H]);
    if (surfaces.every((surface) => contrastRatio(candidate, surface) >= ratio)) return candidate;
  }
  return dir < 0 ? [0, 0, 0] : [255, 255, 255];
}

function lightRoles(a: Rgb): CamRoles {
  const surfaces = { canvas: mixAccent(a, 0.04, "#f5f7f6"), sheet: [255, 255, 255] as Rgb, subtle: mixAccent(a, 0.04, "#f6f8f7") };
  const all = [surfaces.canvas, surfaces.sheet, surfaces.subtle];
  const brandSoft = mixAccent(a, 0.12, "#ffffff");
  return {
    ...surfaces,
    raised: [255, 255, 255],
    hover: mixAccent(a, 0.07, "#ffffff"),
    skeleton: mixAccent(a, 0.06, "#e9ecea"),
    "text-strong": reach(mixAccent(a, 0.14, "#121615"), all, 4.5, -1),
    text: reach(mixAccent(a, 0.1, "#4c5552"), all, 4.5, -1),
    "text-muted": reach(mixAccent(a, 0.08, "#646d6a"), all, 4.5, -1),
    border: mixAccent(a, 0.06, "#e3e6e4"),
    "border-strong": reach(mixAccent(a, 0.1, "#8a928f"), all, 3, -1),
    "brand-text": reach(mixAccent(a, 0.88, "#000000"), [...all, brandSoft], 4.5, -1),
    "brand-soft": brandSoft,
  };
}

function darkRoles(a: Rgb): CamRoles {
  const surfaces = {
    // Keep the graphite layers neutral across tenants. Only accents carry the brand hue.
    canvas: hex("#101112"),
    sheet: hex("#191a1c"),
    raised: hex("#222326"),
    subtle: hex("#202124"),
    hover: hex("#2b2c30"),
  };
  const all = Object.values(surfaces);
  const brandSoft = mixAccent(a, 0.18, surfaces.sheet);
  return {
    ...surfaces,
    skeleton: hex("#303135"),
    "text-strong": reach(hex("#f2f2f3"), all, 4.5, 1),
    text: reach(hex("#c4c5c9"), all, 4.5, 1),
    "text-muted": reach(hex("#a1a1a6"), all, 4.5, 1),
    border: hex("#36373b"),
    "border-strong": reach(hex("#74757a"), all, 3, 1),
    "brand-text": reach(mixAccent(a, 0.52, "#ffffff"), [...all, brandSoft], 4.5, 1),
    "brand-soft": brandSoft,
  };
}

/** Both themes' roles for a brand colour (its readable 600 anchor, as `--theme-primary-600`). */
export function camPalette(brandHex: string): { light: CamRoles; dark: CamRoles } | null {
  const anchor = themeScale(brandHex)?.[600];
  return anchor ? { light: lightRoles(anchor), dark: darkRoles(anchor) } : null;
}

/**
 * Roles the older shadcn tokens (`--background`, `--card`, `--border`, `--input`, `--ring`, …) take in the glass design.
 * Tailwind reads those as `hsl(var(--x) / <alpha>)`, so these roles are also set as HSL triplets (`…-hsl`).
 */
export const CAM_HSL_ROLES = ["sheet", "raised", "subtle", "hover", "text-strong", "text-muted", "border", "border-strong", "brand-text"] as const satisfies readonly CamRole[];

/** "H S% L%" for `hsl(var(--x) / a)`. */
export function rgbToHslTriplet([r, g, b]: Rgb): string {
  const [rn, gn, bn] = [r / 255, g / 255, b / 255];
  const max = Math.max(rn, gn, bn);
  const min = Math.min(rn, gn, bn);
  const l = (max + min) / 2;
  const d = max - min;
  let h = 0;
  let s = 0;
  if (d > 0) {
    s = d / (1 - Math.abs(2 * l - 1));
    h = max === rn ? ((gn - bn) / d) % 6 : max === gn ? (bn - rn) / d + 2 : (rn - gn) / d + 4;
    h = (h * 60 + 360) % 360;
  }
  const round = (n: number) => Math.round(n * 10) / 10;
  return `${round(h)} ${round(s * 100)}% ${round(l * 100)}%`;
}

const NAMES = [
  ...CAM_ROLES.flatMap((role) => [`--cam-light-${role}`, `--cam-dark-${role}`]),
  ...CAM_HSL_ROLES.flatMap((role) => [`--cam-light-${role}-hsl`, `--cam-dark-${role}-hsl`]),
];

/** Sets the tenant's glass roles on `<html>`, or clears them (the glass design off, or no brand: the stylesheet's defaults). */
export function applyCamPalette(root: HTMLElement, brandHex: string | null | undefined): void {
  const palette = brandHex ? camPalette(brandHex) : null;
  if (!palette) {
    for (const name of NAMES) root.style.removeProperty(name);
    return;
  }
  for (const role of CAM_ROLES) {
    root.style.setProperty(`--cam-light-${role}`, palette.light[role].join(" "));
    root.style.setProperty(`--cam-dark-${role}`, palette.dark[role].join(" "));
  }
  for (const role of CAM_HSL_ROLES) {
    root.style.setProperty(`--cam-light-${role}-hsl`, rgbToHslTriplet(palette.light[role]));
    root.style.setProperty(`--cam-dark-${role}-hsl`, rgbToHslTriplet(palette.dark[role]));
  }
}
