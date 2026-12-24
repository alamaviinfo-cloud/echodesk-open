<script setup lang="ts">
import { computed, useId } from "vue";
import type { LocalizedText } from "~/types/surveys";
import { setText, useBuilder } from "~/utils/surveys/builderContext";

/**
 * A survey text in the language being edited. Other languages show the default language's text as the placeholder
 * (an empty one falls back to it); Arabic is typed right to left.
 */
const props = defineProps<{ modelValue: LocalizedText; label: string; multiline?: boolean; maxlength?: number; required?: boolean; error?: string }>();
const emit = defineEmits<{ "update:modelValue": [value: LocalizedText] }>();
const { t } = useI18n();
const builder = useBuilder();
const id = useId();
const lang = builder.editLang;
const value = computed(() => props.modelValue[lang.value] ?? "");
const placeholder = computed(() => (lang.value === builder.defaultLang.value ? "" : props.modelValue[builder.defaultLang.value] ?? ""));
const showRequired = computed(() => props.required && lang.value === builder.defaultLang.value);
const update = (event: Event) => emit("update:modelValue", setText(props.modelValue, lang.value, (event.target as HTMLInputElement).value));
const fieldClass = "block w-full rounded-lg border bg-background px-3 text-sm shadow-sm focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60";
</script>

<template>
  <div class="space-y-1">
    <label :for="id" class="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
      {{ label }}<span v-if="showRequired" class="text-danger">*</span>
      <span class="rounded bg-surface-muted px-1 text-[11px] uppercase">{{ lang }}</span>
      <span v-if="!value && placeholder" class="font-normal">· {{ t("surveys.builder.fallsBack") }}</span>
    </label>
    <textarea
      v-if="multiline" :id="id" rows="2" :value="value" :placeholder="placeholder" :maxlength="maxlength" :dir="lang === 'ar' ? 'rtl' : 'auto'"
      :class="[fieldClass, 'py-2', error ? 'border-danger-border' : 'border-input']" :aria-invalid="error ? 'true' : undefined" @input="update"
    />
    <input
      v-else :id="id" type="text" :value="value" :placeholder="placeholder" :maxlength="maxlength" :dir="lang === 'ar' ? 'rtl' : 'auto'"
      :class="[fieldClass, 'h-10', error ? 'border-danger-border' : 'border-input']" :aria-invalid="error ? 'true' : undefined" @input="update"
    >
    <p v-if="error" class="text-xs text-danger">{{ error }}</p>
  </div>
</template>
