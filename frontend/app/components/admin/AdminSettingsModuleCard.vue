<script setup lang="ts">
import type { ModuleState } from "~/types/modules";
import { moduleDescriptionKey, moduleIcon, moduleLabelKey } from "~/utils/modules";
import AdminSettingsModuleSwitch from "~/components/admin/AdminSettingsModuleSwitch.vue";

/**
 * One module in Settings → Modules: what it is, whether it is on, and which module it still needs. `compact` (phones)
 * draws it as one row (icon, name, one-line description, the switch) instead of a tall card.
 */
const props = defineProps<{
  module: ModuleState;
  readonly?: boolean;
  busy?: boolean;
  /** The menu entries switching it on adds (said before switching). */
  menuAdds?: string[];
  compact?: boolean;
}>();
const emit = defineEmits<{ toggle: [on: boolean] }>();
const { t } = useI18n();

const name = computed(() => t(moduleLabelKey(props.module.key)));
const icon = computed(() => moduleIcon(props.module.key));
const requiresText = computed(() =>
  props.module.missing_requires.length && props.module.chosen
    ? t("settings.modulesTab.requires", { modules: props.module.missing_requires.map((key) => t(moduleLabelKey(key))).join(", ") })
    : "",
);
</script>

<template>
  <li
    v-if="compact"
    class="flex items-center gap-v2-12 border-b border-v2-border py-v2-12"
    :data-testid="`module-card-${module.key}`"
    :data-enabled="module.enabled"
  >
    <component :is="icon" class="size-5 shrink-0" :class="module.enabled ? 'text-v2-brand-text' : 'text-v2-muted'" aria-hidden="true" />
    <div class="min-w-0 flex-1">
      <p class="truncate font-v2-strong text-v2-strong">{{ name }}</p>
      <p class="truncate text-v2-body-sm text-v2-muted">{{ requiresText || t(moduleDescriptionKey(module.key)) }}</p>
    </div>
    <AdminSettingsModuleSwitch :module="module" :name="name" :disabled="readonly" :busy="busy" @toggle="emit('toggle', $event)" />
  </li>
  <li
    v-else
    class="flex h-full flex-col gap-v2-12 rounded-v2-lg border border-v2-border bg-v2-surface p-v2-16 shadow-v2-raised"
    :data-testid="`module-card-${module.key}`"
    :data-enabled="module.enabled"
  >
    <div class="flex items-start justify-between gap-v2-12">
      <span
        class="grid size-10 shrink-0 place-items-center rounded-v2-md"
        :class="module.enabled ? 'bg-v2-brand-soft text-v2-brand-text' : 'bg-v2-subtle text-v2-muted'"
      >
        <component :is="icon" class="size-5" aria-hidden="true" />
      </span>
      <AdminSettingsModuleSwitch :module="module" :name="name" :disabled="readonly" :busy="busy" @toggle="emit('toggle', $event)" />
    </div>
    <div class="min-w-0">
      <p class="font-v2-strong text-v2-strong">{{ name }}</p>
      <p class="mt-v2-4 text-v2-body-sm text-v2-muted">{{ t(moduleDescriptionKey(module.key)) }}</p>
    </div>
    <div v-if="module.default_on || requiresText" class="flex flex-wrap gap-v2-4">
      <UiBadge v-if="module.default_on" variant="primary">{{ t("settings.modulesTab.recommended") }}</UiBadge>
      <UiBadge v-if="requiresText" variant="warning" data-testid="module-requires">{{ requiresText }}</UiBadge>
    </div>
    <p v-if="menuAdds?.length" class="text-v2-body-sm text-v2-muted" :data-testid="`module-menu-adds-${module.key}`">
      {{ t("settings.modulesTab.menuAdds", { items: menuAdds.join(", ") }) }}
    </p>
  </li>
</template>
