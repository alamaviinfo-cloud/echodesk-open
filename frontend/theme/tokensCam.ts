/**
 * Scales of the glass design with no v2 equivalent. They read variables that `app/assets/css/cam.css` sets
 * under `html.cam`, so use them only in glass code: `rounded-cam-layer` (glass shell, 28) · `rounded-cam-sheet`
 * (content sheet, 32) · `ease-cam-spring` / `ease-cam-spring-lively` / `ease-cam-spring-firm` (no overshoot) with `duration-cam-spring` /
 * `duration-cam-spring-lively` · `ease-cam-out`. Glass itself is the `UiGlass` component (or `.cam-glass`).
 */
export const camRadius = { "cam-layer": "var(--cam-radius-layer)", "cam-sheet": "var(--cam-radius-sheet)" } as const;

export const camEasing = {
  "cam-out": "var(--ease-out)",
  "cam-spring": "var(--cam-ease-spring)",
  "cam-spring-lively": "var(--cam-ease-spring-lively)",
  "cam-spring-firm": "var(--cam-ease-spring-firm)",
} as const;

export const camDuration = { "cam-spring": "var(--cam-dur-spring)", "cam-spring-lively": "var(--cam-dur-spring-lively)" } as const;
