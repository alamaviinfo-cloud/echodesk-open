<script setup lang="ts">
import type { ModuleState, ModuleKey } from "~/types/modules";
import { moduleLabelKey } from "~/utils/modules";
import { menuAddedByModule } from "~/utils/menu";
import { mediaBelow } from "~/utils/breakpoints";
import { useMediaQuery } from "~/composables/useMediaQuery";
import UiCardGrid from "~/components/ui/CardGrid.vue";
import UiSection from "~/components/ui/Section.vue";

/**
 * Settings → Modules: every module as a card with an on/off switch (a compact row on phones). Switching one off asks
 * first and hides its pages; nothing is deleted. Switching one on needs no question.
 */
const props = defineProps<{ charityId: string; readonly: boolean }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const modules = useModules();
const { confirm } = useConfirm();
const phone = useMediaQuery(mediaBelow("md"));

const states = ref<ModuleState[] | null>(null);
const failed = ref(false);
const busyKey = ref<ModuleKey | null>(null);

const available = computed(() => states.value ?? []);
const onCount = computed(() => available.value.filter((m) => m.enabled).length);

/** What switching an off module on adds to the menu, computed with the real menu over the modules on now. */
function menuEntriesOf(module: ModuleState): string[] {
  if (!states.value) return [];
  const on = new Set(states.value.filter((m) => m.enabled && m.key !== module.key).map((m) => m.key));
  return menuAddedByModule(module.key, (key) => on.has(key)).map((item) => t(item.labelKey));
}
const menuAdds = (module: ModuleState) => (module.enabled ? [] : menuEntriesOf(module));

/** Asks before switching off, and names the menu entries that go (the same ones switching it on added). */
function askToTurnOff(module: ModuleState): Promise<boolean> {
  const name = t(moduleLabelKey(module.key));
  const pages = menuEntriesOf(module);
  return confirm({
    title: t("settings.modulesTab.offConfirm.title", { module: name }),
    message: pages.length
      ? t("settings.modulesTab.offConfirm.pages", { pages: pages.join(", ") })
      : t("settings.modulesTab.offConfirm.generic"),
    confirmText: t("settings.modulesTab.offConfirm.action"),
  });
}

// Each read carries its charity and ticket: an answer for another charity (or an older read) is dropped.
let reads = 0;
async function load() {
  const [id, read] = [props.charityId, ++reads];
  failed.value = false;
  try {
    const answer = await api.get<ModuleState[]>(`/charities/${id}/modules`);
    if (id === props.charityId && read === reads) states.value = answer;
  } catch {
    if (id === props.charityId && read === reads) failed.value = true;
  }
}

async function toggle(module: ModuleState, on: boolean) {
  if (props.readonly) return;
  if (!on && !(await askToTurnOff(module))) return;
  const id = props.charityId;
  busyKey.value = module.key;
  try {
    const answer = await api.put<ModuleState[]>(`/charities/${id}/modules/${module.key}`, { enabled: on });
    if (id === props.charityId) states.value = answer;
    const name = t(moduleLabelKey(module.key));
    toast.success(t(on ? "settings.modulesTab.turnedOn" : "settings.modulesTab.turnedOff", { module: name }));
    // The menu and the route guard read the modules context.
    void modules.refresh();
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busyKey.value = null;
  }
}

// A switch drops the previous charity's modules at once (no stale cards while the new ones load).
watch(() => props.charityId, (id, before) => {
  if (before && id !== before) states.value = null;
  void load();
}, { immediate: true });

</script>

<template>
  <UiSection :title="t('settings.modulesTab.title')" :description="t('settings.modulesTab.description')" flush landmark data-testid="settings-modules">
    <p v-if="readonly" class="text-v2-body-sm text-v2-muted" data-testid="modules-readonly">{{ t("settings.modulesTab.readOnly") }}</p>

    <UiErrorState v-if="failed" compact @retry="load" />
    <UiSkeletonList v-else-if="!states" variant="cards" :rows="6" />
    <template v-else>
      <h3 class="flex items-baseline gap-v2-8 text-v2-body font-v2-strong text-v2-strong">
        {{ t("settings.modulesTab.available") }}
        <span class="text-v2-body-sm font-v2-regular text-v2-muted" data-testid="modules-on-count">{{ t("settings.modulesTab.onCount", { on: onCount, total: available.length }) }}</span>
      </h3>
      <UiCardGrid size="sm" class="max-md:gap-0" :label="t('settings.modulesTab.available')" data-testid="modules-available">
        <AdminSettingsModuleCard
          v-for="module in available"
          :key="module.key"
          :module="module"
          :readonly="readonly"
          :busy="busyKey === module.key"
          :menu-adds="menuAdds(module)"
          :compact="phone"
          @toggle="toggle(module, $event)"
        />
      </UiCardGrid>

    </template>

  </UiSection>
</template>
