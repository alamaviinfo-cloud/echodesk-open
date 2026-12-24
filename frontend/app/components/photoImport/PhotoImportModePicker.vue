<script setup lang="ts">
import { useId } from "vue";
import { ClipboardList, FileText, ListOrdered } from "lucide-vue-next";
import type { PhotoImportMode } from "~/types/photoImport";
import { MODES } from "~/utils/photoImport";

/** What is photographed, chosen before anything is picked: it decides the fields the model is asked for. */
defineProps<{ modelValue: PhotoImportMode | null; allowed: Record<PhotoImportMode, boolean>; disabled?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [mode: PhotoImportMode] }>();
const { t } = useI18n();
const name = useId();
const ICONS = { form: ClipboardList, list: ListOrdered, document: FileText } as const;
</script>

<template>
  <fieldset class="m-0 min-w-0 space-y-v2-8 border-0 p-0" :disabled="disabled" data-testid="photo-import-modes">
    <legend class="mb-v2-8 text-v2-body font-v2-strong text-v2-strong">{{ t("photoImport.upload.modeTitle") }}</legend>
    <div class="grid gap-v2-8 md:grid-cols-3">
      <label
        v-for="mode in MODES"
        :key="mode"
        class="flex items-start gap-v2-12 rounded-v2-md border p-v2-12"
        :class="[
          modelValue === mode ? 'border-v2-brand bg-v2-brand-soft' : 'border-v2-border bg-v2-surface',
          allowed[mode] ? 'cursor-pointer' : 'cursor-not-allowed opacity-60',
        ]"
      >
        <input
          type="radio"
          :name="name"
          :value="mode"
          :checked="modelValue === mode"
          :disabled="!allowed[mode]"
          class="mt-0.5 size-4 shrink-0"
          :data-testid="`photo-import-mode-${mode}`"
          @change="emit('update:modelValue', mode)"
        />
        <span class="min-w-0">
          <span class="flex items-center gap-v2-8 text-v2-body font-v2-strong text-v2-strong">
            <component :is="ICONS[mode]" class="size-4" aria-hidden="true" /> {{ t(`photoImport.modes.${mode}`) }}
          </span>
          <span class="block text-v2-body-sm text-v2-muted">{{ t(`photoImport.modeHints.${mode}`) }}</span>
          <span v-if="!allowed[mode]" class="block text-v2-caption text-v2-muted">{{ t("photoImport.upload.modeForbidden") }}</span>
        </span>
      </label>
    </div>
  </fieldset>
</template>
