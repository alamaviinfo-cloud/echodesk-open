<script setup lang="ts">
import type { ModuleState } from "~/types/modules";

/**
 * A module's on/off switch (card and phone row). Controlled: it shows `module.chosen` and only asks to change it;
 * it moves when the server's answer changes `chosen`, never on its own (switching off asks first).
 */
const props = defineProps<{ module: ModuleState; name: string; disabled?: boolean; busy?: boolean }>();
const emit = defineEmits<{ toggle: [on: boolean] }>();
const { t } = useI18n();

function onChange(event: Event) {
  const input = event.target as HTMLInputElement;
  emit("toggle", input.checked);
  input.checked = props.module.chosen;
}
</script>

<template>
  <label class="relative inline-flex shrink-0 cursor-pointer items-center has-[:disabled]:cursor-not-allowed">
    <span class="sr-only">{{ t("settings.modulesTab.toggle", { module: name }) }}</span>
    <input
      type="checkbox"
      role="switch"
      class="peer sr-only"
      :checked="module.chosen"
      :disabled="disabled || busy"
      :aria-busy="busy"
      :data-testid="`module-toggle-${module.key}`"
      @change="onChange"
    />
    <span
      class="h-6 w-10 rounded-full bg-control-track transition-colors duration-150 peer-checked:bg-v2-brand peer-focus-visible:ring-2 peer-focus-visible:ring-ring peer-focus-visible:ring-offset-2 peer-disabled:opacity-50 [@media(pointer:coarse)]:h-7 [@media(pointer:coarse)]:w-12"
      aria-hidden="true"
    />
    <span
      class="pointer-events-none absolute left-1 top-1 size-4 rounded-full bg-on-solid shadow transition-transform duration-150 peer-checked:translate-x-4 [@media(pointer:coarse)]:size-5 [@media(pointer:coarse)]:peer-checked:translate-x-5"
      aria-hidden="true"
    />
    <span class="sr-only">{{ module.enabled ? t("settings.modulesTab.on") : t("settings.modulesTab.off") }}</span>
  </label>
</template>
