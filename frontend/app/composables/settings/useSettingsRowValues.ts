import { computed } from "vue";

/**
 * The current value of a Settings row in words ("Example Relief · Europe/Istanbul", "4 modules on"). Read only from
 * what the page already holds, never a request of its own. A row with nothing to say returns "" and shows its
 * description instead.
 */
export function useSettingsRowValues() {
  const { t } = useI18n();
  const charity = useCharity();
  const modules = useModules();

  const join = (...parts: (string | null | undefined)[]) => parts.filter(Boolean).join(" · ");

  const values = computed<Record<string, string>>(() => {
    const org = charity.current.value;
    const on = modules.enabled.value.length;
    return {
      general: org ? join(org.name, org.timezone) : "",
      profile: org ? join(org.email, org.phone) : "",
      modules: on ? t("settings.cam.value.modulesOn", { count: on }, on) : "",
    };
  });

  return (id: string): string => values.value[id] ?? "";
}
