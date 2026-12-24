/**
 * `/tasks` opens on the person's own tasks (`/tasks/me`) unless the address asks for a view (any query) or the person
 * comes from inside the tasks pages ("back to Tasks" shows the boards).
 */
export function tasksOpensOnMine(query: Record<string, unknown>, previousPath: string | null | undefined): boolean {
  if (Object.keys(query).length) return false;
  const from = previousPath ?? "";
  return !(from === "/tasks" || from.startsWith("/tasks/") || from.startsWith("/tasks?"));
}

export type HomeGreeting = "morning" | "day" | "evening" | "night";

/** The home page greets by the time of day: 05–11 morning, 11–17 day, 17–22 evening. */
export function homeGreeting(hour: number): HomeGreeting {
  if (hour >= 5 && hour < 11) return "morning";
  if (hour >= 11 && hour < 17) return "day";
  if (hour >= 17 && hour < 22) return "evening";
  return "night";
}

/** At most this many rows in the home queue, so the page stays scannable. */
export const HOME_QUEUE_MAX = 5;
