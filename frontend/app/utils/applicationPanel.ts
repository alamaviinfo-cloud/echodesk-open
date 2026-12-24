/** The applications inbox keys its rows `app-<id>`, so the address of an open panel (`?item=app-<id>`) says what it is. */
export const APPLICATION_KEY_PREFIX = "app-";

/** The application's id: the key without its prefix, "" for anything else. */
export function applicationIdOf(key: string): string {
  return key.startsWith(APPLICATION_KEY_PREFIX) ? key.slice(APPLICATION_KEY_PREFIX.length) : "";
}
