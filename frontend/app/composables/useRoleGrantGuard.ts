import type { Role } from "~/types";
import { roleGrantGuard } from "~/utils/roleGrantGuard";

/** The signed-in person's grant guard for the role screens: UI only, the server refuses an over-grant itself. */
export function useRoleGrantGuard(roles: () => readonly Role[]) {
  const charity = useCharity();
  return computed(() => roleGrantGuard(charity.permissions.value ?? null, roles()));
}
