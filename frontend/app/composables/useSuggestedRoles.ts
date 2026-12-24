import { computed, ref, watch } from "vue";
import type { Role } from "~/types";
import { isSuggestedRoleItem, type SuggestedRoleItem } from "~/utils/suggestedRoles";

/**
 * Module-offered ready roles (`GET /rbac/charities/{id}/suggested-roles`, `POST .../suggested-roles/{key}`).
 * Only queries when the caller can view or create roles (`roles.view` / `roles.create` / owner).
 */
export function useSuggestedRoles() {
  const api = useApi();
  const charity = useCharity();

  const charityId = computed(() => charity.current.value?.id ?? "");
  const canView = computed(
    () =>
      (charity.isOwner?.value ?? false) ||
      charity.hasPermission("roles.view") ||
      charity.hasPermission("roles.create"),
  );
  const canCreate = computed(() => (charity.isOwner?.value ?? false) || charity.hasPermission("roles.create"));

  const items = ref<SuggestedRoleItem[]>([]);
  const loading = ref(false);
  const creatingKey = ref<string | null>(null);

  async function load(): Promise<void> {
    const reqCharity = charityId.value;
    if (!reqCharity || !canView.value) {
      items.value = [];
      loading.value = false;
      return;
    }
    loading.value = true;
    try {
      const res = await api.get<unknown>(`/rbac/charities/${encodeURIComponent(reqCharity)}/suggested-roles`);
      if (charityId.value !== reqCharity) return;
      items.value = Array.isArray(res) ? res.filter(isSuggestedRoleItem) : [];
    } catch {
      if (charityId.value === reqCharity) items.value = [];
    } finally {
      if (charityId.value === reqCharity) loading.value = false;
    }
  }

  async function createAsIs(key: string): Promise<Role> {
    const reqCharity = charityId.value;
    creatingKey.value = key;
    try {
      const role = await api.post<Role>(
        `/rbac/charities/${encodeURIComponent(reqCharity)}/suggested-roles/${encodeURIComponent(key)}`,
      );
      await load();
      return role;
    } finally {
      creatingKey.value = null;
    }
  }

  watch(charityId, (next, prev) => {
    if (prev && next !== prev) {
      items.value = [];
      void load();
    }
  });

  return {
    items,
    loading,
    creatingKey,
    canView,
    canCreate,
    load,
    createAsIs,
  };
}
