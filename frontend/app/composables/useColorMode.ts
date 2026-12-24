import { computed } from "vue";
import type { ColorPreference, ResolvedColorMode } from "~/utils/colorMode";

/** DOM and persistence belong to the client plugin; components only express a choice. */
export function useColorMode() {
  const preference = useState<ColorPreference>("appearance:preference", () => "system");
  const resolved = useState<ResolvedColorMode>("appearance:resolved", () => "light");
  const user = useState<{ id: string } | null>("auth:user", () => null);
  const token = useState<string | null>("auth:access", () => null);
  const ready = computed(() => !token.value || !!user.value?.id);
  function setPreference(value: ColorPreference) { preference.value = value; }
  return { preference: computed(() => preference.value), resolved: computed(() => resolved.value), ready, setPreference };
}
