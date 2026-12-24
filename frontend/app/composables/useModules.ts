import type { ModuleKey } from "~/types/modules";
import type { CharityBootstrap } from "~/types";

interface ModulesContext {
  charityId: string;
  modules: ModuleKey[];
}

/**
 * Which modules are on for the current organization, and whether its access is paused. Loaded once per organization
 * (it comes with the bootstrap request) and shared by the menu, the route guard and the layout. The backend refuses
 * the requests of a module that is off; this only decides what the app shows.
 */
export function useModules() {
  const api = useApi();
  const charity = useCharity();
  const state = useState<ModulesContext | null>("modules:context", () => null);

  // A context fetched for another organization (mid-switch) counts as unknown.
  const context = computed(() => (state.value && state.value.charityId === charity.current.value?.id ? state.value : null));

  /** The answer of `GET /charities/{id}/bootstrap`. A malformed one counts as unknown rather than "no modules". */
  function seed(charityId: string, boot: Pick<CharityBootstrap, "modules">) {
    state.value = Array.isArray(boot.modules) ? { charityId, modules: boot.modules } : null;
  }

  async function refresh() {
    const id = charity.current.value?.id;
    if (!id) return;
    try {
      const boot = await api.get<CharityBootstrap>(`/charities/${id}/bootstrap`);
      if (charity.current.value?.id === id) seed(id, boot);
    } catch {
      // Not answered: what is known stays; an unknown context hides nothing and the server still decides.
    }
  }

  async function ensure() {
    if (!context.value) await refresh();
  }

  /** An unknown context (not loaded yet, or the request failed) hides nothing. */
  const hasModule = (key: ModuleKey): boolean => !context.value || context.value.modules.includes(key);

  return {
    enabled: computed<ModuleKey[]>(() => context.value?.modules ?? []),
    blocked: computed(() => charity.current.value?.is_active === false),
    hasModule,
    refresh,
    ensure,
    seed,
  };
}
