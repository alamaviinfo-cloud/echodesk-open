/** Short vibration patterns for field flows (Android; iOS Safari has no Vibration API). */
const PATTERNS = {
  tap: 10,
  success: 35,
  error: [60, 40, 60],
} as const;

export type HapticKind = keyof typeof PATTERNS;

/** Buzzes the phone when the device supports it; silently does nothing otherwise. */
export function haptic(kind: HapticKind): void {
  if (typeof navigator === "undefined" || typeof navigator.vibrate !== "function") return;
  try {
    const pattern = PATTERNS[kind];
    navigator.vibrate(typeof pattern === "number" ? pattern : [...pattern]);
  } catch {
    // Some browsers throw when vibration is blocked (no user gesture yet).
  }
}
