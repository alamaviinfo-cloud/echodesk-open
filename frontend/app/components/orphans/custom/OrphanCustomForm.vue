<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { CustomValues, OrphanCustomField } from "~/types/orphans";
import { customPatch, draftOf, missingRequired, type CustomDraft } from "~/utils/orphanCustomFields";
import OrphanCustomFieldInput from "~/components/orphans/custom/OrphanCustomFieldInput.vue";

// The edit form of the organization's fields (the file's and the household's). Sends only what changed;
// a required field left empty is refused here first (the server refuses it too).
export interface CustomSave {
  custom: CustomValues;
  household_custom: CustomValues;
}

const props = defineProps<{ fields: OrphanCustomField[]; file: CustomValues; household: CustomValues; busy?: boolean }>();
const emit = defineEmits<{ save: [patch: CustomSave]; cancel: [] }>();
const { t } = useI18n();

const fileFields = computed(() => props.fields.filter((f) => f.target === "file"));
const householdFields = computed(() => props.fields.filter((f) => f.target === "household"));
const draft = ref<CustomDraft>({});
const tried = ref(false);
watch(
  () => [props.fields, props.file, props.household],
  () => {
    draft.value = { ...draftOf(fileFields.value, props.file), ...draftOf(householdFields.value, props.household) };
  },
  { immediate: true },
);
const missing = computed(() => missingRequired(props.fields, draft.value));

function submit() {
  tried.value = true;
  if (missing.value.length) return;
  emit("save", {
    custom: customPatch(fileFields.value, props.file, draft.value),
    household_custom: customPatch(householdFields.value, props.household, draft.value),
  });
}
</script>

<template>
  <form class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2" data-testid="custom-form" @submit.prevent="submit">
    <OrphanCustomFieldInput v-for="field in fields" :key="field.id" v-model="draft[field.key]" :field="field" />
    <p v-if="tried && missing.length" class="text-v2-body-sm text-v2-danger sm:col-span-2" role="alert" data-testid="custom-missing">
      {{ t("orphanFields.values.missing", { names: fields.filter((f) => missing.includes(f.key)).map((f) => f.label).join(", ") }) }}
    </p>
    <div class="flex justify-end gap-v2-8 sm:col-span-2">
      <UiButton variant="outline" type="button" @click="emit('cancel')">{{ t("common.cancel") }}</UiButton>
      <UiButton type="submit" :loading="busy" data-testid="custom-save">{{ t("common.save") }}</UiButton>
    </div>
  </form>
</template>
