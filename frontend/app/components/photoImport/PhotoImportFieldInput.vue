<script setup lang="ts">
import { computed } from "vue";
import type { PhotoImportGroupKind, PhotoImportSchemaField } from "~/types/photoImport";
import { boolChoice, choiceLabelKey, joinMulti, MAX_VALUE_LENGTH, splitMulti } from "~/utils/photoImport";

/**
 * The editor of one read value by its schema type. Values stay text, as the importers read them: a list is comma
 * separated, yes/no are the words. A value the model read that fits no choice is kept as an option of its own, so
 * nothing changes until the person picks something else. Text is bound as a value, never rendered as HTML.
 */
const props = defineProps<{ kind: PhotoImportGroupKind; spec: PhotoImportSchemaField | null; value: string; disabled?: boolean }>();
const emit = defineEmits<{ "update:value": [value: string] }>();
const { t, te } = useI18n();

const type = computed(() => props.spec?.type ?? "text");
const choiceLabel = (choice: string) => {
  const key = choiceLabelKey(props.kind, props.spec?.key ?? "", choice);
  return key && te(key) ? t(key) : choice;
};

const choiceOptions = computed(() => {
  const choices = props.spec?.choices ?? [];
  const options = choices.map((choice) => ({ value: choice, label: choiceLabel(choice) }));
  const read = props.value.trim();
  return read && !choices.includes(read) ? [{ value: read, label: t("photoImport.field.asRead", { value: read }) }, ...options] : options;
});

const multiOptions = computed(() => {
  const choices = props.spec?.choices ?? [];
  const extra = splitMulti(props.value).filter((item) => !choices.includes(item));
  return [...choices.map((choice) => ({ value: choice, label: choiceLabel(choice) })), ...extra.map((item) => ({ value: item, label: t("photoImport.field.asRead", { value: item }) }))];
});

const YES = "evet";
const NO = "hayır";
const boolValue = computed(() => {
  const choice = boolChoice(props.value);
  return choice === "yes" ? YES : choice === "no" ? NO : props.value;
});
const boolOptions = computed(() => {
  const options = [{ value: YES, label: t("photoImport.field.yes") }, { value: NO, label: t("photoImport.field.no") }];
  const read = props.value.trim();
  return read && !boolChoice(read) ? [{ value: read, label: t("photoImport.field.asRead", { value: read }) }, ...options] : options;
});

const placeholder = computed(() => (type.value === "date" ? t("photoImport.field.datePlaceholder") : ""));
const inputmode = computed(() => (type.value === "int" ? "numeric" : type.value === "decimal" ? "decimal" : undefined));
</script>

<template>
  <UiSelect
    v-if="type === 'choice'"
    :model-value="value"
    :options="choiceOptions"
    :placeholder="t('photoImport.field.empty')"
    :disabled="disabled"
    @update:model-value="emit('update:value', $event)"
  />
  <UiCheckboxGroup
    v-else-if="type === 'multi'"
    :model-value="splitMulti(value)"
    :options="multiOptions"
    :disabled="disabled"
    @update:model-value="emit('update:value', joinMulti($event))"
  />
  <UiSelect
    v-else-if="type === 'bool'"
    :model-value="boolValue"
    :options="boolOptions"
    :placeholder="t('photoImport.field.empty')"
    :disabled="disabled"
    @update:model-value="emit('update:value', $event)"
  />
  <UiInput
    v-else
    :model-value="value"
    :placeholder="placeholder"
    :inputmode="inputmode"
    :maxlength="MAX_VALUE_LENGTH"
    :disabled="disabled"
    autocomplete="off"
    @update:model-value="emit('update:value', $event)"
  />
</template>
