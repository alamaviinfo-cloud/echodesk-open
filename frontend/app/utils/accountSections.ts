/** The account page: a section list beside one section (`?tab=`). */
export type AccountSection = "profile" | "security" | "notifications" | "device";

/** `device` (the shared-device switch) shows only to people who collect forms. */
export function accountSections(collects: boolean): AccountSection[] {
  return ["profile", "security", "notifications", ...(collects ? (["device"] as const) : [])];
}
