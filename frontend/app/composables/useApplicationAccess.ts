import { computed } from "vue";
import type { ApplicationKind } from "~/types/applications";
import type { ModuleKey } from "~/types/modules";

const KINDS: ApplicationKind[] = ["volunteer", "beneficiary"];
const MODULE: Record<ApplicationKind, ModuleKey> = { volunteer: "volunteers", beneficiary: "beneficiaries" };

/**
 * Which kinds of application forms the user may see / build / review. A volunteer form needs the volunteers module
 * and `volunteers.*`; an aid form the beneficiaries module and `beneficiaries.*` (the backend checks the same pair on
 * every request).
 */
export function useApplicationAccess() {
  const charity = useCharity();
  const modules = useModules();

  function can(kind: ApplicationKind, action: "view" | "edit" | "delete" | "view_sensitive"): boolean {
    return modules.hasModule(MODULE[kind]) && charity.hasPermission(`${MODULE[kind]}.${action}`);
  }

  const viewKinds = computed(() => KINDS.filter((k) => can(k, "view")));
  const editKinds = computed(() => KINDS.filter((k) => can(k, "edit")));
  return { can, viewKinds, editKinds };
}
