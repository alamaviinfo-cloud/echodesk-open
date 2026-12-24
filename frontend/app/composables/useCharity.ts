import type { Charity, CharityBootstrap, UserPermissions } from "~/types";
import { useNotificationUnread } from "~/composables/useNotificationFeed";
import { isClient } from "~/utils/env";

/**
 * Manages the currently active charity context.
 * After login, the user selects a charity — all subsequent
 * API calls and permission checks use this context.
 */
export function useCharity() {
  const current = useState<Charity | null>("charity:current", () => null);
  const permissions = useState<UserPermissions | null>("charity:permissions", () => null);
  // The charity whose startup context (modules, unread count) came with the bootstrap request.
  const bootstrapped = useState<string | null>("charity:bootstrapped", () => null);

  function setCurrent(charity: Charity) {
    // Another charity's permissions must never linger after a switch.
    if (current.value?.id !== charity.id) {
      permissions.value = null;
      bootstrapped.value = null;
    }
    current.value = charity;
    if (isClient) {
      localStorage.setItem("current_charity_id", charity.id);
    }
  }

  function clear() {
    current.value = null;
    permissions.value = null;
    bootstrapped.value = null;
    if (isClient) {
      localStorage.removeItem("current_charity_id");
    }
  }

  function setPermissions(value: UserPermissions | null) {
    permissions.value = value;
  }

  /** Check if the current user has a specific permission in this charity */
  function hasPermission(codename: string): boolean {
    if (!permissions.value) return false;
    return permissions.value.permissions.includes(codename);
  }

  function hasAnyPermission(...codenames: string[]): boolean {
    if (!permissions.value) return false;
    return codenames.some((c) => permissions.value!.permissions.includes(c));
  }

  /** `Membership.is_owner` from my-permissions — what the server's owner checks use, not the role name. */
  const isOwner = computed(() => permissions.value?.is_owner === true);

  function hasRole(roleName: string): boolean {
    if (!permissions.value) return false;
    return permissions.value.roles.includes(roleName);
  }

  /**
   * Opens a charity with its whole startup context in one request (`/bootstrap`): the charity, my
   * permissions, its modules (they decide the menu) and the bell's unread count.
   * Throws when the charity can't be opened (not a member any more); nothing changes then.
   */
  async function load(charityId: string) {
    const boot = await useApi().get<CharityBootstrap>(`/charities/${charityId}/bootstrap`);
    setCurrent(boot.charity);
    setPermissions(boot.permissions);
    useModules().seed(boot.charity.id, boot);
    useNotificationUnread().value = boot.unread_notifications;
    bootstrapped.value = boot.charity.id;
  }

  /** True when `load` brought this charity's startup context (so the bell need not ask for its count). */
  function isBootstrapped(charityId: string | null | undefined): boolean {
    return !!charityId && bootstrapped.value === charityId;
  }

  /** Restore the charity chosen last time (localStorage), with its startup context. */
  async function hydrate() {
    if (!isClient) return;
    const storedId = localStorage.getItem("current_charity_id");
    if (!storedId) return;
    try {
      await load(storedId);
    } catch {
      clear();
    }
  }

  return {
    current: readonly(current),
    permissions: readonly(permissions),
    setCurrent,
    setPermissions,
    clear,
    load,
    hydrate,
    isBootstrapped,
    hasPermission,
    hasAnyPermission,
    hasRole,
    isOwner,
  };
}
