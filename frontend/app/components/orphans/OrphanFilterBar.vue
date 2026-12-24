<script setup lang="ts">
import { computed } from "vue";
import type { FilterDef, FilterModel, FilterOption } from "~/utils/filterBar";
import type { OrphanCustomField, PersonRef } from "~/types/orphans";
import { FILTERABLE, filterValue, withFilter } from "~/utils/orphanCustomFields";
import { ORPHAN_CLASSES, ORPHAN_STATUSES, GENDERS, choiceOptions, statusFamily } from "~/utils/orphans";

// The list's search and filters (kept in the URL by the page).
const props = defineProps<{ modelValue: FilterModel; workers: PersonRef[]; customFields?: OrphanCustomField[] }>();
const emit = defineEmits<{ "update:modelValue": [model: FilterModel] }>();

const { t } = useI18n();
const AGES = Array.from({ length: 19 }, (_, age) => ({ value: String(age), label: String(age) }));
const yesNo = computed(() => [{ value: "1", label: t("common.yes") }, { value: "0", label: t("common.no") }]);

const defs = computed<FilterDef[]>(() => {
  const any = t("orphans.list.any");
  // Wide screens show every box as a chip named by its label; the phone sheet keeps the label above the box (an empty
  // box only says "Any"). Chips first, then the boxes.
  const box = (key: string, label: string, options: FilterOption[]): FilterDef => ({ type: "select", key, label, options, placeholder: any, labelled: true });
  const status: FilterDef = {
    type: "chips", key: "status", label: t("orphans.list.status"), multiple: true,
    options: ORPHAN_STATUSES.map((s) => ({ value: s, label: t(`orphans.statuses.${s}`), family: statusFamily(s) })),
  };
  const gender = box("gender", t("orphans.fields.child_gender"), choiceOptions(t, "orphans.genders", GENDERS));
  const waiting = box("waiting", t("orphans.fields.on_waiting_list"), yesNo.value);
  const workers = [{ value: "me", label: t("orphans.list.mine") }, { value: "none", label: t("orphans.list.noWorker") }, ...props.workers.map((w) => ({ value: w.id, label: w.name }))];
  return [
    status,
    // A class chip lists every child in that group (the server matches `classes`): double orphans under paternal too.
    { type: "chips", key: "orphan_class", label: t("orphans.fields.orphan_class"), multiple: true, options: choiceOptions(t, "orphans.classes", ORPHAN_CLASSES) },
    gender,
    { type: "range", label: t("orphans.fields.age"), minKey: "age_min", maxKey: "age_max", minLabel: t("orphans.list.ageMin"), maxLabel: t("orphans.list.ageMax"), options: AGES, placeholder: any },
    waiting,
    box("worker", t("orphans.fields.responsible_worker"), workers),
    box("missing_documents", t("orphans.list.missingDocuments"), yesNo.value),
  ];
});

// One box per choice or yes/no field of the organization (never a sensitive one), kept as `custom` pairs.
const customBoxes = computed(() =>
  (props.customFields ?? [])
    .filter((f) => !f.retired && !f.sensitive && FILTERABLE.includes(f.field_type))
    .map((f) => ({
      field: f,
      options: f.field_type === "yes_no" ? [{ value: "true", label: t("common.yes") }, { value: "false", label: t("common.no") }] : f.options.map((o) => ({ value: o, label: o })),
    })),
);
const pairs = (model: FilterModel) => (Array.isArray(model.custom) ? model.custom : model.custom ? [model.custom] : []);
/** The slot's own fields, shown behind "More" on wide screens: counted there and emptied by "Clear". */
const MORE_KEYS = ["community", "country", "source_partner", "source_period", "custom"];
const text = (model: FilterModel, key: string) => (Array.isArray(model[key]) ? model[key][0] : model[key]) ?? "";
</script>

<template>
  <UiFilterBar
    :model-value="modelValue"
    :filters="defs"
    :search-placeholder="t('orphans.list.search')"
    :more-keys="MORE_KEYS"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #filters="{ model, set }">
      <UiFormField :label="t('orphans.fields.community')">
        <UiInput :model-value="text(model, 'community')" data-testid="orphan-filter-community" @change="set('community', ($event.target as HTMLInputElement).value.trim())" />
      </UiFormField>
      <UiFormField :label="t('orphans.fields.country')">
        <UiInput :model-value="text(model, 'country')" data-testid="orphan-filter-country" @change="set('country', ($event.target as HTMLInputElement).value.trim())" />
      </UiFormField>
      <UiFormField :label="t('orphans.fields.source_partner')">
        <UiInput :model-value="text(model, 'source_partner')" data-testid="orphan-filter-source" @change="set('source_partner', ($event.target as HTMLInputElement).value.trim())" />
      </UiFormField>
      <UiFormField :label="t('orphans.fields.source_period')">
        <UiInput :model-value="text(model, 'source_period')" data-testid="orphan-filter-period" @change="set('source_period', ($event.target as HTMLInputElement).value.trim())" />
      </UiFormField>
      <UiFormField v-for="box in customBoxes" :key="box.field.id" :label="box.field.label">
        <UiSelect
          :model-value="filterValue(pairs(model), box.field.key)"
          :options="box.options"
          :placeholder="t('orphans.list.any')"
          :data-testid="`orphan-filter-custom-${box.field.key}`"
          @update:model-value="set('custom', withFilter(pairs(model), box.field.key, String($event ?? '')))"
        />
      </UiFormField>
    </template>
  </UiFilterBar>
</template>
