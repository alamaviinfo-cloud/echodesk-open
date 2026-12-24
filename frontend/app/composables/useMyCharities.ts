import type { Charity } from "~/types";

/**
 * The organizations the signed-in person belongs to. A server normally holds one organization, so nothing offers a
 * choice; the switcher shows only for a person with several, which the server allows through a setting.
 */
export function useMyCharities() {
  const api = useApi();
  const list = useState<Charity[] | null>("charity:mine", () => null);
  const several = computed(() => (list.value?.length ?? 0) > 1);

  async function load(): Promise<Charity[]> {
    const mine = await api.get<Charity[]>("/charities");
    list.value = mine;
    return mine;
  }

  /** Asks once per visit; when that fails the switcher simply stays hidden. */
  async function ensure() {
    if (!list.value) await load().catch(() => {});
  }

  /** After joining an organization: the next `ensure` asks again. */
  function forget() {
    list.value = null;
  }

  return { list: readonly(list), several, load, ensure, forget };
}
