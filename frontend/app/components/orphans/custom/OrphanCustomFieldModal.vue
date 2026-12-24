<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { CustomFieldInput, CustomFieldTarget, CustomFieldType, OrphanCustomField } from "~/types/orphans";
import { CUSTOM_FIELD_TARGETS, CUSTOM_FIELD_TYPES, WITH_OPTIONS, parseOptions } from "~/utils/orphanCustomFields";

// Add or change one of the organization's fields. The key is made by the server from the label and never
// changes; the target is chosen once; the type only while no record holds a value (the server says so).
const props = defineProps<{ open: boolean; field: OrphanCustomField | null; busy: boolean }>();
const emit = defineEmits<{ save: [body: CustomFieldInput]; close: [] }>();
const { t } = useI18n();
const charity = useCharity();
// Making a sensitive field ordinary shows its values on every file: only an identity holder may (the server checks).
const sensitiveLocked = computed(() => !!props.field?.sensitive && !charity.hasPermission("orphans.identity"));

const label = ref("");
const target = ref<CustomFieldTarget>("file");
const fieldType = ref<CustomFieldType>("text");
const optionsText = ref("");
const section = ref("");
const helpText = ref("");
const required = ref(false);
const sensitive = ref(false);
const tried = ref(false);

watch(
  () => [props.open, props.field],
  () => {
    const f = props.field;
    label.value = f?.label ?? "";
    target.value = f?.target ?? "file";
    fieldType.value = f?.field_type ?? "text";
    optionsText.value = (f?.options ?? []).join("\n");
    section.value = f?.section ?? "";
    helpText.value = f?.help_text ?? "";
    required.value = f?.required ?? false;
    sensitive.value = f?.sensitive ?? false;
    tried.value = false;
  },
  { immediate: true },
);

const needsOptions = computed(() => WITH_OPTIONS.includes(fieldType.value));
const options = computed(() => parseOptions(optionsText.value));
const labelError = computed(() => (tried.value && !label.value.trim() ? t("orphanFields.settings.labelRequired") : ""));
const optionsError = computed(() => (tried.value && needsOptions.value && !options.value.length ? t("orphanFields.settings.optionsRequired") : ""));
const typeOptions = computed(() => CUSTOM_FIELD_TYPES.map((value) => ({ value, label: t(`orphanFields.types.${value}`) })));
const targetOptions = computed(() => CUSTOM_FIELD_TARGETS.map((value) => ({ value, label: t(`orphanFields.targets.${value}`) })));

function submit() {
  tried.value = true;
  if (labelError.value || optionsError.value) return;
  emit("save", {
    label: label.value.trim(),
    ...(props.field ? {} : { target: target.value }),
    field_type: fieldType.value,
    options: needsOptions.value ? options.value : [],
    section: section.value.trim(),
    help_text: helpText.value.trim(),
    required: required.value,
    sensitive: sensitive.value,
  });
}
</script>

<template>
  <UiModal :open="open" :title="field ? t('orphanFields.settings.editTitle') : t('orphanFields.settings.addTitle')" size="md" @close="emit('close')">
    <form class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2" data-testid="custom-field-form" @submit.prevent="submit">
      <UiFormField :label="t('orphanFields.settings.label')" :error="labelError" required class="sm:col-span-2">
        <UiInput v-model="label" :maxlength="120" data-testid="custom-field-label" />
      </UiFormField>
      <UiFormField :label="t('orphanFields.settings.target')" :hint="field ? t('orphanFields.settings.targetFixed') : undefined">
        <UiSelect v-model="target" :options="targetOptions" :disabled="!!field" data-testid="custom-field-target" />
      </UiFormField>
      <UiFormField :label="t('orphanFields.settings.type')">
        <UiSelect v-model="fieldType" :options="typeOptions" data-testid="custom-field-type" />
      </UiFormField>
      <UiFormField v-if="needsOptions" :label="t('orphanFields.settings.options')" :hint="t('orphanFields.settings.optionsHint')" :error="optionsError" class="sm:col-span-2">
        <UiTextarea v-model="optionsText" :rows="4" data-testid="custom-field-options" />
      </UiFormField>
      <UiFormField :label="t('orphanFields.settings.section')" :hint="t('orphanFields.settings.sectionHint')">
        <UiInput v-model="section" :maxlength="60" data-testid="custom-field-section" />
      </UiFormField>
      <UiFormField :label="t('orphanFields.settings.help')">
        <UiInput v-model="helpText" :maxlength="300" />
      </UiFormField>
      <label class="flex items-center gap-v2-8 text-v2-body-sm sm:col-span-2">
        <input v-model="required" type="checkbox" class="size-4" data-testid="custom-field-required" /> {{ t("orphanFields.settings.required") }}
      </label>
      <label class="flex items-start gap-v2-8 text-v2-body-sm sm:col-span-2">
        <input v-model="sensitive" type="checkbox" class="mt-0.5 size-4" :disabled="sensitiveLocked" data-testid="custom-field-sensitive" />
        <span>{{ t("orphanFields.settings.sensitive") }}<span class="block text-v2-caption text-v2-muted">{{ t("orphanFields.settings.sensitiveHint") }}</span></span>
      </label>
      <div class="flex justify-end gap-v2-8 sm:col-span-2">
        <UiButton variant="outline" type="button" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
        <UiButton type="submit" :loading="busy" data-testid="custom-field-save">{{ t("common.save") }}</UiButton>
      </div>
    </form>
  </UiModal>
</template>
