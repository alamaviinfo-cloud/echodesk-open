<script setup lang="ts">
import { NOTE_MAX, noteError } from "~/utils/orphanWorkflow";

// The close form of a module task: the result and what was done (required). In the window, or, in the glass design, in the row.
defineProps<{ tried: boolean }>();
const emit = defineEmits<{ submit: [] }>();
const outcome = defineModel<"done" | "cancelled">("outcome", { required: true });
const note = defineModel<string>("note", { required: true });
const { t } = useI18n();
</script>

<template>
  <form class="space-y-v2-12" data-testid="task-close-form" @submit.prevent="emit('submit')">
    <fieldset class="m-0 space-y-v2-8 border-0 p-0">
      <legend class="mb-v2-4 text-v2-body-sm font-medium">{{ t("orphans.tasks.result") }}</legend>
      <label v-for="value in (['done', 'cancelled'] as const)" :key="value" class="flex min-h-10 items-center gap-v2-8">
        <input v-model="outcome" type="radio" name="task-outcome" :value="value" class="size-4" /> {{ t(`orphans.tasks.status.${value}`) }}
      </label>
    </fieldset>
    <UiFormField :label="t('orphans.tasks.closeNote')" :hint="t('orphans.workflow.noteHint')" :error="tried && noteError(note) ? t('orphans.workflow.errors.noteRequired') : undefined" required>
      <UiTextarea v-model="note" :rows="3" :maxlength="NOTE_MAX" data-testid="task-close-note" />
    </UiFormField>
    <slot />
  </form>
</template>
