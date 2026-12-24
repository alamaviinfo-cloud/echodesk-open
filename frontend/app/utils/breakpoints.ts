import { V2_BREAKPOINTS } from "../../theme/tokensV2";

/**
 * The only place a width breakpoint becomes a media query (Tailwind `screens` read the same
 * tokens). `useMediaQuery(mediaBelow("md"))` is true exactly where Tailwind's unprefixed classes apply and `md:`
 * ones do not. Phone layout: below `md`; mobile shell: below `lg`.
 */
export const BREAKPOINTS = V2_BREAKPOINTS;
export type Breakpoint = keyof typeof BREAKPOINTS;

/** Widths below `bp`, e.g. `mediaBelow("md")` = `(max-width: 767px)`. */
export function mediaBelow(bp: Breakpoint): string {
  return `(max-width: ${BREAKPOINTS[bp] - 1}px)`;
}

