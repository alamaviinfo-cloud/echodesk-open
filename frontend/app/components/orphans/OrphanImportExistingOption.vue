<script setup lang="ts">
import { useId } from "vue";
import type { ExistingMode } from "~/types/orphans";

// Rows naming a file already in the system ("Eski kod" or "Sistem dosya no"): treated as duplicates (default) or used
// to update those files — only the filled cells are written, an empty cell never deletes anything (backend
// importing.py, update mode). Changing it reads the sheet again: what each row does and what must be mapped change.
defineProps<{ modelValue: ExistingMode; disabled?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [mode: ExistingMode] }>();

const { t } = useI18n();
const name = useId();
const MODES: ExistingMode[] = ["skip", "update"];
</script>

<template>
  <fieldset class="m-0 min-w-0 space-y-v2-8 border-0 p-0" :disabled="disabled" data-testid="orphan-import-existing">
    <legend class="mb-v2-8 text-v2-body font-v2-strong text-v2-strong">{{ t("orphans.import.existing.title") }}</legend>
    <label
      v-for="mode in MODES"
      :key="mode"
      class="flex cursor-pointer items-start gap-v2-12 rounded-v2-md border p-v2-12"
      :class="modelValue === mode ? 'border-v2-brand bg-v2-brand-soft' : 'border-v2-border bg-v2-surface'"
    >
      <input
        type="radio"
        :name="name"
        :value="mode"
        :checked="modelValue === mode"
        class="mt-0.5 size-4 shrink-0"
        :data-testid="`import-existing-${mode}`"
        @change="emit('update:modelValue', mode)"
      />
      <span class="min-w-0">
        <span class="block text-v2-body font-v2-strong text-v2-strong">{{ t(`orphans.import.existing.${mode}`) }}</span>
        <span class="block text-v2-body-sm text-v2-muted">{{ t(`orphans.import.existing.${mode}Hint`) }}</span>
      </span>
    </label>
  </fieldset>
</template>
