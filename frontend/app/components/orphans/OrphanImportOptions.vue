<script setup lang="ts">
import { useId } from "vue";
import type { DuplicateMode } from "~/utils/orphanImport";

// What happens to rows that look like a child already in the system or twice in the file: left out (default) or
// imported anyway after the person looked at them.
defineProps<{ modelValue: DuplicateMode; duplicates: number; disabled?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [mode: DuplicateMode] }>();

const { t } = useI18n();
const name = useId();
const MODES: DuplicateMode[] = ["skip", "create"];
</script>

<template>
  <fieldset class="m-0 min-w-0 space-y-v2-8 border-0 p-0" :disabled="disabled" data-testid="orphan-import-options">
    <legend class="mb-v2-8 text-v2-body font-v2-strong text-v2-strong">
      {{ t("orphans.import.options.title") }}
      <span class="ms-v2-4 font-v2-regular text-v2-muted">{{ t("orphans.import.options.count", { n: duplicates }) }}</span>
    </legend>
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
        :data-testid="`import-duplicate-${mode}`"
        @change="emit('update:modelValue', mode)"
      />
      <span class="min-w-0">
        <span class="block text-v2-body font-v2-strong text-v2-strong">{{ t(`orphans.import.options.${mode}`) }}</span>
        <span class="block text-v2-body-sm text-v2-muted">{{ t(`orphans.import.options.${mode}Hint`) }}</span>
      </span>
    </label>
  </fieldset>
</template>
