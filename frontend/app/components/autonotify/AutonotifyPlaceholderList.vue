<script setup lang="ts">
import type { AutoNotifyLocale, AutoNotifyPlaceholder } from "~/types/autonotify";
import { useAutoNotifyWords } from "~/composables/useAutoNotifyWords";

/** The fields a text may use; a click puts `{field}` where the cursor was. Each shows a sample in the text's language. */
defineProps<{ placeholders: AutoNotifyPlaceholder[]; locale: AutoNotifyLocale; disabled?: boolean }>();
const emit = defineEmits<{ insert: [key: string] }>();

const { t } = useI18n();
const words = useAutoNotifyWords();
const token = (key: string) => `{${key}}`;
</script>

<template>
  <div class="space-y-v2-8" data-testid="autonotify-placeholders">
    <p class="text-v2-body-sm font-v2-strong text-v2-strong">{{ t("autonotify.ui.editor.placeholders") }}</p>
    <p class="text-v2-caption text-v2-muted">{{ t("autonotify.ui.editor.placeholdersHint") }}</p>
    <ul class="flex flex-wrap gap-v2-8">
      <li v-for="placeholder in placeholders" :key="placeholder.key">
        <button
          type="button"
          class="flex min-h-11 flex-col items-start rounded-v2-md border border-v2-border bg-v2-surface px-v2-12 py-v2-4 text-start transition-colors duration-150 hover:bg-v2-subtle disabled:cursor-not-allowed disabled:opacity-60 sm:min-h-0"
          :disabled="disabled"
          :data-testid="`autonotify-placeholder-${placeholder.key}`"
          @click="emit('insert', placeholder.key)"
        >
          <span class="text-v2-body-sm text-v2-text">
            <code class="font-v2-strong text-v2-brand-text">{{ token(placeholder.key) }}</code>
            {{ words.placeholderLabel(placeholder.key, placeholder.label_key) }}
          </span>
          <span v-if="placeholder.sample[locale]" class="text-v2-caption text-v2-muted" :dir="locale === 'ar' ? 'rtl' : undefined">
            {{ t("autonotify.ui.editor.sample", { value: placeholder.sample[locale] }) }}
          </span>
        </button>
      </li>
    </ul>
  </div>
</template>
