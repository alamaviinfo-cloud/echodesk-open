import { watch } from "vue";
import { createColorModeController } from "~/utils/colorModeController";
import { onLocalSignOut } from "~/utils/signOutHooks";
import type { ColorPreference, ResolvedColorMode } from "~/utils/colorMode";

export default defineNuxtPlugin({
  name: "color-mode",
  enforce: "pre",
  setup(nuxtApp) {
    const preference = useState<ColorPreference>("appearance:preference", () => "system");
    const resolved = useState<ResolvedColorMode>("appearance:resolved", () => "light");
    const user = useState<{ id: string } | null>("auth:user", () => null);
    const authenticated = useState<string | null>("auth:access", () => null);
    let syncing = false;
    const controller = createColorModeController(window, (choice, mode) => {
      syncing = true;
      preference.value = choice;
      resolved.value = mode;
      syncing = false;
    });
    const stopChoice = watch(preference, (value) => { if (!syncing) controller.choose(value); }, { flush: "sync" });
    const stopUser = watch(() => user.value?.id, (id) => { if (id) controller.forUser(id); }, { flush: "sync" });
    // Only a real sign-out forgets the account: an offline or 5xx launch keeps the session hint and its theme.
    const stopSignOut = onLocalSignOut(() => controller.forUser(null));
    // auth.client.ts may already have completed before this pre-plugin is called in tests/alternate hosts.
    if (user.value?.id) controller.forUser(user.value.id);
    // Layouts without a header still need the account's id before its choice can be saved.
    nuxtApp.hook("app:mounted", () => { if (authenticated.value && !user.value) void useCurrentUser().ensure(); });
    if (import.meta.hot) import.meta.hot.dispose(() => { stopChoice(); stopUser(); stopSignOut(); controller.dispose(); });
  },
});
