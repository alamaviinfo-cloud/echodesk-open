<script setup lang="ts">
import { Check } from "lucide-vue-next";
import { COLOR_PRESETS, contrastRatio, parseHex, readableAnchor, toHex } from "~/utils/theme";

/**
 * Brand color: "Default", a few presets or a custom #RRGGBB, with a live preview and a
 * contrast check against white text (too-light colors are darkened for buttons).
 */
defineProps<{ disabled?: boolean }>();
const color = defineModel<string>({ required: true });
const { t } = useI18n();
const fmt = useFormat();

const custom = ref(color.value);
watch(color, (value) => (custom.value = value));

const valid = computed(() => !color.value || !!parseHex(color.value));
const rgb = computed(() => (color.value ? parseHex(color.value) : null));
const ratio = computed(() => (rgb.value ? contrastRatio(rgb.value, [255, 255, 255]) : null));
const previewHex = computed(() => (rgb.value ? toHex(readableAnchor(rgb.value).rgb) : ""));
const adjusted = computed(() => !!rgb.value && readableAnchor(rgb.value).adjusted);

function pick(value: string) {
  color.value = value;
}

function onCustom(value: string) {
  custom.value = value.trim();
  const normalized = custom.value.startsWith("#") ? custom.value : `#${custom.value}`;
  if (parseHex(normalized)) color.value = normalized.toUpperCase();
  else if (!custom.value) color.value = "";
}
</script>

<template>
  <div class="space-y-3" data-testid="settings-color">
    <div class="flex flex-wrap items-center gap-2" role="group" :aria-label="t('settings.brand.color')">
      <button
        type="button"
        class="inline-flex h-9 items-center gap-1.5 rounded-full border px-3 text-sm transition-colors duration-150 [@media(pointer:coarse)]:h-11"
        :class="!color ? 'border-primary-600 bg-primary-50 text-primary-700' : 'border-border text-slate-700 hover:border-slate-300'"
        :aria-pressed="!color"
        :disabled="disabled"
        data-testid="settings-color-default"
        @click="pick('')"
      >
        <Check v-if="!color" class="size-3.5" aria-hidden="true" />{{ t("settings.brand.colorDefault") }}
      </button>
      <button
        v-for="preset in COLOR_PRESETS"
        :key="preset"
        type="button"
        class="grid size-9 place-items-center rounded-full ring-offset-2 transition-[box-shadow] duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [@media(pointer:coarse)]:size-11"
        :class="color === preset && 'ring-2 ring-slate-900'"
        :style="{ backgroundColor: preset }"
        :aria-pressed="color === preset"
        :aria-label="t('settings.brand.colorPick', { color: preset })"
        :disabled="disabled"
        :data-testid="`settings-color-${preset.slice(1)}`"
        @click="pick(preset)"
      >
        <Check v-if="color === preset" class="size-4 text-white" aria-hidden="true" />
      </button>
    </div>

    <UiFormField :label="t('settings.brand.colorCustom')" :error="valid ? undefined : t('settings.brand.invalidColor')" class="max-w-xs">
      <div class="flex items-center gap-2">
        <input
          type="color"
          class="h-10 w-12 shrink-0 cursor-pointer rounded-lg border border-input bg-background p-1"
          :value="color || '#4F46E5'"
          :disabled="disabled"
          :aria-label="t('settings.brand.colorCustom')"
          @input="pick(($event.target as HTMLInputElement).value.toUpperCase())"
        />
        <UiInput :model-value="custom" placeholder="#4F46E5" maxlength="7" :disabled="disabled" data-testid="settings-color-input" @update:model-value="onCustom" />
      </div>
    </UiFormField>

    <div v-if="rgb && ratio !== null" class="flex flex-wrap items-center gap-3" data-testid="settings-color-preview">
      <span class="inline-flex h-9 items-center rounded-lg px-4 text-sm font-medium text-white" :style="{ backgroundColor: previewHex }">
        {{ t("settings.brand.previewButton") }}
      </span>
      <p class="text-xs" :class="adjusted ? 'text-amber-700' : 'text-slate-600'" data-testid="settings-color-contrast">
        {{ t(adjusted ? "settings.brand.contrastAdjusted" : "settings.brand.contrastOk", { ratio: fmt.number(ratio, 1) }) }}
      </p>
    </div>
  </div>
</template>
