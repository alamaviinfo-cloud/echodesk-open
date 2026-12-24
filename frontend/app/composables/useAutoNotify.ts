import { ref } from "vue";
import type {
  AutoNotifyLogFilters,
  AutoNotifyLogPage,
  AutoNotifyPreview,
  AutoNotifyPreviewInput,
  AutoNotifyRule,
  AutoNotifyRuleUpdate,
  AutoNotifySettings,
  AutoNotifySettingsInput,
  AutoNotifyTestSent,
} from "~/types/autonotify";
import { logQuery } from "~/utils/autonotify";

type LoadState = "loading" | "ready" | "error";

/**
 * Automatic e-mails (`/charities/{id}/auto-notifications/…`): `autonotify.view` reads
 * rules, previews, settings and the send log; `autonotify.manage` changes them and sends a test to oneself. A
 * `scope` ("applications.form:<id>") addresses one record's override. Calls throw; callers toast.
 */
export function useAutoNotifyApi(charityId: string) {
  const api = useApi();
  const base = `/charities/${charityId}/auto-notifications`;
  const rulePath = (key: string, scope?: string | null, tail = "") => {
    const path = `${base}/rules/${encodeURIComponent(key)}${tail}`;
    return scope ? `${path}?scope=${encodeURIComponent(scope)}` : path;
  };

  function listRules(filter: { module?: string; recordKind?: string; scope?: string | null } = {}) {
    const query = new URLSearchParams();
    if (filter.module) query.set("module", filter.module);
    if (filter.recordKind) query.set("record_kind", filter.recordKind);
    if (filter.scope) query.set("scope", filter.scope);
    const search = query.toString();
    return api.get<AutoNotifyRule[]>(`${base}/rules${search ? `?${search}` : ""}`);
  }

  return {
    listRules,
    getRule: (key: string, scope?: string | null) => api.get<AutoNotifyRule>(rulePath(key, scope)),
    updateRule: (key: string, patch: AutoNotifyRuleUpdate, scope?: string | null) => api.patch<AutoNotifyRule>(rulePath(key, scope), patch),
    resetRule: (key: string, scope?: string | null) => api.delete(rulePath(key, scope)),
    preview: (key: string, input: AutoNotifyPreviewInput, scope?: string | null) =>
      api.post<AutoNotifyPreview>(rulePath(key, scope, "/preview"), input),
    sendTest: (key: string, input: AutoNotifyPreviewInput, scope?: string | null) =>
      api.post<AutoNotifyTestSent>(rulePath(key, scope, "/send-test"), input),
    getSettings: () => api.get<AutoNotifySettings>(`${base}/settings`),
    saveSettings: (input: AutoNotifySettingsInput) => api.put<AutoNotifySettings>(`${base}/settings`, input),
    log: (filters: AutoNotifyLogFilters, page: number, pageSize: number) =>
      api.get<AutoNotifyLogPage>(`${base}/log?${logQuery(filters, page, pageSize)}`),
  };
}

export type AutoNotifyApi = ReturnType<typeof useAutoNotifyApi>;

/**
 * The rule list of the settings page and of a record's tab. With a `scope`, the rules are read as they apply to that
 * record; each carries the organization's own state (`org_state`) the record departs from.
 */
export function useAutoNotifyRules(charityId: string, options: { module?: string; scope?: string | null } = {}) {
  const api = useApi();
  const client = useAutoNotifyApi(charityId);
  const state = ref<LoadState>("loading");
  const error = ref("");
  const rules = ref<AutoNotifyRule[]>([]);

  async function load() {
    state.value = "loading";
    try {
      rules.value = await client.listRules({ module: options.module, scope: options.scope });
      state.value = "ready";
    } catch (err) {
      error.value = api.resolveError(err);
      state.value = "error";
    }
  }

  function replace(rule: AutoNotifyRule) {
    rules.value = rules.value.map((row) => (row.key === rule.key ? rule : row));
    return rule;
  }

  async function update(key: string, patch: AutoNotifyRuleUpdate) {
    return replace(await client.updateRule(key, patch, options.scope));
  }

  /** Back to the default: the built-in rule at the organization, the organization's rule for a record. */
  async function reset(key: string) {
    await client.resetRule(key, options.scope);
    return replace(await client.getRule(key, options.scope));
  }

  return { state, error, rules, scope: options.scope ?? null, client, load, update, reset, replace };
}

export type AutoNotifyRulesController = ReturnType<typeof useAutoNotifyRules>;

export const LOG_PAGE_SIZE = 50;

/**
 * The send log, newest first, a page at a time. `fixed` filters (a record's tab) always apply; the person's own
 * filters start the list again from its first page.
 */
export function useAutoNotifyLog(charityId: string, fixed: AutoNotifyLogFilters = {}) {
  const api = useApi();
  const client = useAutoNotifyApi(charityId);
  const state = ref<LoadState>("loading");
  const error = ref("");
  const rows = ref<AutoNotifyLogPage["items"]>([]);
  const total = ref(0);
  const page = ref(1);
  const filters = ref<AutoNotifyLogFilters>({});
  let latest = 0;

  async function load(toPage = page.value) {
    const call = ++latest;
    state.value = "loading";
    try {
      const result = await client.log({ ...filters.value, ...fixed }, toPage, LOG_PAGE_SIZE);
      if (call !== latest) return;
      rows.value = result.items;
      total.value = result.total;
      page.value = result.page;
      state.value = "ready";
    } catch (err) {
      if (call !== latest) return;
      error.value = api.resolveError(err);
      state.value = "error";
    }
  }

  function setFilters(next: AutoNotifyLogFilters) {
    filters.value = next;
    return load(1);
  }

  const pages = () => Math.max(1, Math.ceil(total.value / LOG_PAGE_SIZE));

  return { state, error, rows, total, page, filters, pages, load, setFilters };
}
