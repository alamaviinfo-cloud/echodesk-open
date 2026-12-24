import colors from "tailwindcss/colors";
import plugin from "tailwindcss/plugin";
import { darkTint, parseHex, type Rgb } from "../app/utils/theme";

/**
 * Dark mode for existing feature classes (`bg-white`, `text-slate-500`, `border-red-200`, …), chosen by
 * the colour's purpose rather than by inverting its hue. A bridged class reads a `--dk-*` variable with its
 * own Tailwind colour as the fallback. The variables exist only under `:root.dark` on screen, so light mode,
 * print and `.theme-paper` render exactly the Tailwind colour. New UI uses the semantic tokens instead.
 */
const NEUTRALS = ["slate", "gray", "zinc", "neutral", "stone"] as const;
export const HUES = ["red", "orange", "amber", "yellow", "lime", "green", "emerald", "teal", "cyan", "sky", "blue", "indigo", "violet", "purple", "fuchsia", "pink", "rose"] as const;
const SHADES = [50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950] as const;
type Shade = (typeof SHADES)[number];
type Palette = Record<string, Record<string, string>>;

const triplet = (rgb: Rgb) => rgb.join(" ");
const raw = (family: string, shade: Shade) => triplet(parseHex((colors as unknown as Record<string, Record<Shade, string>>)[family]![shade])!);
const bridged = (token: string, fallback: string) => `rgb(var(--dk-${token}, ${fallback}) / <alpha-value>)`;
const INDIGO_400 = parseHex(colors.indigo[400])!;

/** Dark value of every `--dk-*` purpose. RGB triplets; `var()` reuses a semantic token or the tenant brand. */
export const DARK_PURPOSES: Record<string, string> = {
  surface: "var(--theme-surface)",
  "app-bg": "var(--theme-app-bg)",
  muted: "var(--surface-muted)",
  hover: "var(--surface-hover)",
  strong: "59 76 102",
  text: "var(--theme-text-main)",
  "text-muted": "var(--theme-text-muted)",
  "text-faint": "100 116 139",
  border: "51 71 97",
  input: "101 117 139",
  "primary-text": "var(--brand-dark-text, 165 180 252)",
  "primary-soft": `var(--brand-dark-soft, ${triplet(darkTint(INDIGO_400, "border"))})`,
  ...Object.fromEntries([50, 100, 200, 300].map((shade, index) => [`primary-${shade}`, `var(--brand-dark-surface-${shade}, ${triplet(darkTint(INDIGO_400, index))})`])),
};
for (const hue of HUES) {
  const c400 = parseHex(colors[hue][400])!;
  DARK_PURPOSES[`${hue}-surface`] = triplet(darkTint(c400, 0));
  DARK_PURPOSES[`${hue}-muted`] = triplet(darkTint(c400, 1));
  DARK_PURPOSES[`${hue}-border`] = triplet(darkTint(c400, "border"));
  DARK_PURPOSES[`${hue}-text`] = raw(hue, 300);
}

/** Purpose of each bridged shade in dark mode; shades left out keep their Tailwind colour in both themes. */
function map(families: readonly string[], purpose: (family: string, shade: Shade) => string | null): Palette {
  return Object.fromEntries(families.map((family) => [family, Object.fromEntries(SHADES.flatMap((shade) => {
    const token = purpose(family, shade);
    return token ? [[shade, bridged(token, raw(family, shade))]] : [];
  }))]));
}

export const legacyBackgrounds: Palette = {
  white: { DEFAULT: bridged("surface", "255 255 255") },
  ...map(NEUTRALS, (_, shade) => ({ 50: "app-bg", 100: "muted", 200: "hover", 300: "strong" } as Record<number, string>)[shade] ?? null),
  ...map(HUES, (hue, shade) => shade === 50 ? `${hue}-surface` : shade <= 300 ? `${hue}-muted` : null),
  primary: Object.fromEntries([50, 100, 200, 300].map((shade) => [shade, bridged(`primary-${shade}`, `var(--theme-primary-${shade})`)])),
};
export const legacyText: Palette = {
  ...map(NEUTRALS, (_, shade) => shade >= 700 ? "text" : shade >= 400 ? "text-muted" : shade >= 200 ? "text-faint" : null),
  ...map(HUES, (hue, shade) => shade >= 400 ? `${hue}-text` : null),
  primary: {
    DEFAULT: bridged("primary-text", "var(--theme-primary-600)"),
    ...Object.fromEntries([400, 500, 600, 700, 800, 900, 950].map((shade) => [shade, bridged("primary-text", `var(--theme-primary-${shade})`)])),
  },
};
export const legacyBorders: Palette = {
  ...map(NEUTRALS, (_, shade) => shade <= 200 ? "border" : shade <= 600 ? "input" : "text"),
  ...map(HUES, (hue, shade) => shade <= 300 ? `${hue}-border` : `${hue}-text`),
  primary: Object.fromEntries(SHADES.map((shade) => [shade, bridged(shade <= 300 ? "primary-soft" : "primary-text", `var(--theme-primary-${shade})`)])),
};
/** Avatar and timeline cut-outs (`ring-white`) take the surface they sit on. */
export const legacyRings: Palette = { ...legacyBorders, white: { DEFAULT: bridged("surface", "255 255 255") } };

/** Declares the purposes for dark screens only, and drops them again on paper. */
export const legacyDarkBridge = plugin(({ addBase }) => {
  const names = Object.keys(DARK_PURPOSES).map((name) => `--dk-${name}`);
  addBase({ "@media screen": { ":root.dark": Object.fromEntries(names.map((name, i) => [name, Object.values(DARK_PURPOSES)[i]!])) } });
  addBase({ ".theme-paper": Object.fromEntries(names.map((name) => [name, "initial"])) });
});
