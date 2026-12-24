<script setup lang="ts">
import { nextTick } from "vue";
import type { AutoNotifyLocale, AutoNotifyRule, AutoNotifyTextField } from "~/types/autonotify";
import { insertPlaceholder, TEXT_FIELDS } from "~/utils/autonotify";

/**
 * One language's subject and body, with the field list beside them. The
 * last field the cursor was in receives a clicked field name; the body when none was.
 */
const props = defineProps<{
  rule: AutoNotifyRule;
  locale: AutoNotifyLocale;
  modelValue: Record<AutoNotifyTextField, string>;
  /** Messages per field (already in words). */
  problems: Partial<Record<AutoNotifyTextField, string>>;
  readonly?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: Record<AutoNotifyTextField, string>] }>();

const { t } = useI18n();
const root = ref<HTMLElement | null>(null);
const lastField = ref<AutoNotifyTextField>("body");
const customized = computed(() => new Set(props.rule.templates[props.locale].customized));
const dir = computed(() => (props.locale === "ar" ? "rtl" : "ltr"));

function set(field: AutoNotifyTextField, value: string) {
  emit("update:modelValue", { ...props.modelValue, [field]: value });
}

function remember(event: FocusEvent) {
  const field = (event.target as HTMLElement | null)?.dataset?.field as AutoNotifyTextField | undefined;
  if (field && TEXT_FIELDS.includes(field)) lastField.value = field;
}

async function insert(key: string) {
  const field = lastField.value;
  const element = root.value?.querySelector<HTMLInputElement | HTMLTextAreaElement>(`[data-field="${field}"]`);
  const text = props.modelValue[field];
  const result = insertPlaceholder(text, key, element?.selectionStart ?? text.length, element?.selectionEnd ?? text.length);
  set(field, result.text);
  await nextTick();
  element?.focus();
  element?.setSelectionRange(result.caret, result.caret);
}
</script>

<template>
  <div ref="root" class="space-y-v2-16" data-testid="autonotify-text-fields" @focusin="remember">
    <UiFormField
      v-for="field in TEXT_FIELDS"
      :key="field"
      :label="t(`autonotify.ui.editor.fields.${field}`)"
      :hint="customized.has(field) ? t('autonotify.ui.editor.customized') : t(`autonotify.ui.editor.hints.${field}`)"
      :error="problems[field]"
    >
      <UiTextarea
        v-if="field !== 'subject'"
        :model-value="modelValue[field]"
        :rows="10"
        :disabled="readonly"
        :dir="dir"
        :data-field="field"
        :data-testid="`autonotify-field-${field}`"
        @update:model-value="(value: string) => set(field, value)"
      />
      <UiInput
        v-else
        :model-value="modelValue[field]"
        :disabled="readonly"
        :dir="dir"
        :data-field="field"
        :data-testid="`autonotify-field-${field}`"
        @update:model-value="(value: string) => set(field, value)"
      />
    </UiFormField>
    <AutonotifyPlaceholderList :placeholders="rule.placeholders" :locale="locale" :disabled="readonly" @insert="insert" />
  </div>
</template>
