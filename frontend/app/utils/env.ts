/** Returns true when running in the browser (not during SSR). */
export const isClient = typeof window !== "undefined";
