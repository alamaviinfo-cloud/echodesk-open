interface UnsubscribeInfo {
  charity_name: string;
  unsubscribed: boolean;
}

type State = "loading" | "ready" | "done" | "notFound" | "error";

/**
 * The public page behind the link at the bottom of every reminder e-mail (`/unsubscribe/[token]`). Opening it changes
 * nothing, because mail scanners open links too; the person confirms with a button. No login, so it talks to the API
 * with `fetch` like the other public pages.
 */
export function useUnsubscribe(token: string) {
  const config = useRuntimeConfig();
  const url = `${config.public.apiBase}/public/auto-notifications/unsubscribe/${encodeURIComponent(token)}`;
  const info = ref<UnsubscribeInfo | null>(null);
  const state = ref<State>("loading");
  const problem = ref("");
  const busy = ref(false);

  /** Asks the server; the state the page should show when that fails depends on what was asked. */
  async function ask(method: "GET" | "POST", failedState: State) {
    problem.value = "";
    try {
      const res = await fetch(url, { method });
      if (res.status === 404) {
        state.value = "notFound";
        return;
      }
      if (!res.ok) {
        problem.value = res.status === 429 ? "unsubscribe.tooMany" : "errors.generic";
        state.value = failedState;
        return;
      }
      info.value = (await res.json()) as UnsubscribeInfo;
      state.value = info.value.unsubscribed ? "done" : "ready";
    } catch {
      problem.value = "errors.network";
      state.value = failedState;
    }
  }

  async function load() {
    state.value = "loading";
    await ask("GET", "error");
  }

  async function confirm() {
    if (busy.value) return;
    busy.value = true;
    await ask("POST", "ready");
    busy.value = false;
  }

  return { info, state, problem, busy, load, confirm };
}
