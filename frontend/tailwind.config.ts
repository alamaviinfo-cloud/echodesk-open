import type { Config } from "tailwindcss";
import { legacyBackgrounds, legacyBorders, legacyDarkBridge, legacyRings, legacyText } from "./theme/legacyPalette";
import { camDuration, camEasing, camRadius } from "./theme/tokensCam";
import { v2Colors, v2FontSize, v2FontWeight, v2Radius, v2Screens, v2Shadow, v2Spacing } from "./theme/tokensV2";

export default {
  darkMode: "class",
  content: [
    "./app/**/*.{vue,ts,tsx,js,jsx}",
  ],
  theme: {
    // Design system v2 breakpoints (theme/tokensV2.ts → V2_BREAKPOINTS), Tailwind's default values.
    screens: v2Screens,
    container: {
      center: true,
      padding: "1rem",
      screens: { "2xl": "1280px" },
    },
    extend: {
      colors: {
        primary: {
          50: "rgb(var(--theme-primary-50) / <alpha-value>)",
          100: "rgb(var(--theme-primary-100) / <alpha-value>)",
          200: "rgb(var(--theme-primary-200) / <alpha-value>)",
          300: "rgb(var(--theme-primary-300) / <alpha-value>)",
          400: "rgb(var(--theme-primary-400) / <alpha-value>)",
          500: "rgb(var(--theme-primary-500) / <alpha-value>)",
          600: "rgb(var(--theme-primary-600) / <alpha-value>)",
          700: "rgb(var(--theme-primary-700) / <alpha-value>)",
          800: "rgb(var(--theme-primary-800) / <alpha-value>)",
          900: "rgb(var(--theme-primary-900) / <alpha-value>)",
          950: "rgb(var(--theme-primary-950) / <alpha-value>)",
          DEFAULT: "hsl(var(--primary) / <alpha-value>)",
          foreground: "hsl(var(--primary-foreground) / <alpha-value>)",
        },
        surface: "rgb(var(--theme-surface) / <alpha-value>)",
        "surface-raised": "rgb(var(--surface-raised) / <alpha-value>)",
        "surface-hover": "rgb(var(--surface-hover) / <alpha-value>)",
        "surface-muted": "rgb(var(--surface-muted) / <alpha-value>)",
        "control-track": "rgb(var(--control-track) / <alpha-value>)",
        "on-solid": "rgb(var(--on-solid) / <alpha-value>)",
        "solid-dark": "rgb(var(--solid-dark) / <alpha-value>)",
        "on-solid-dark": "rgb(var(--on-solid-dark) / <alpha-value>)",
        "logo-surface": "rgb(var(--logo-surface) / <alpha-value>)",
        field: "rgb(var(--field) / <alpha-value>)",
        skeleton: "rgb(var(--skeleton) / <alpha-value>)",
        ...Object.fromEntries(["danger", "success", "warning", "info"].map((name) => [name, {
          DEFAULT: `rgb(var(--${name}-text) / <alpha-value>)`,
          surface: `rgb(var(--${name}-surface) / <alpha-value>)`,
          border: `rgb(var(--${name}-border) / <alpha-value>)`,
        }])),
        "app-bg": "rgb(var(--theme-app-bg) / <alpha-value>)",
        border: "hsl(var(--border) / <alpha-value>)",
        input: "hsl(var(--input) / <alpha-value>)",
        ring: "hsl(var(--ring) / <alpha-value>)",
        background: "hsl(var(--background) / <alpha-value>)",
        foreground: "hsl(var(--foreground) / <alpha-value>)",
        secondary: {
          DEFAULT: "hsl(var(--secondary) / <alpha-value>)",
          foreground: "hsl(var(--secondary-foreground) / <alpha-value>)",
        },
        muted: {
          DEFAULT: "hsl(var(--muted) / <alpha-value>)",
          foreground: "hsl(var(--muted-foreground) / <alpha-value>)",
        },
        accent: {
          DEFAULT: "hsl(var(--accent) / <alpha-value>)",
          foreground: "hsl(var(--accent-foreground) / <alpha-value>)",
        },
        destructive: {
          DEFAULT: "hsl(var(--destructive) / <alpha-value>)",
          foreground: "hsl(var(--destructive-foreground) / <alpha-value>)",
        },
        card: {
          DEFAULT: "hsl(var(--card) / <alpha-value>)",
          foreground: "hsl(var(--card-foreground) / <alpha-value>)",
        },
        // Design system v2: `*-v2-*` utilities for new code; see theme/tokensV2.ts.
        v2: v2Colors,
      },
      fontSize: v2FontSize,
      fontWeight: v2FontWeight,
      spacing: v2Spacing,
      backgroundColor: legacyBackgrounds,
      gradientColorStops: legacyBackgrounds,
      textColor: legacyText,
      placeholderColor: legacyText,
      borderColor: legacyBorders,
      divideColor: legacyBorders,
      ringColor: legacyRings,
      // Focus rings sit on the surface around them, not on a white band in dark mode.
      ringOffsetColor: { DEFAULT: "rgb(var(--theme-surface))" },
      borderRadius: {
        panel: "24px",
        card: "16px",
        pill: "9999px",
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
        ...v2Radius,
        ...camRadius,
      },
      transitionTimingFunction: camEasing,
      transitionDuration: camDuration,
      fontFamily: {
        sans: ["Inter Variable", "Inter", "ui-sans-serif", "system-ui", "-apple-system", "sans-serif"],
      },
      boxShadow: {
        soft: "0 1px 3px 0 rgba(0, 0, 0, 0.05)",
        ...v2Shadow,
      },
    },
  },
  plugins: [legacyDarkBridge],
} satisfies Config;
