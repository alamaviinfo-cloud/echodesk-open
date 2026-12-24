<script setup lang="ts">
import { computed } from "vue";
import { Copy, Trash2 } from "lucide-vue-next";
import type { PhotoImportField, PhotoImportGroup, PhotoImportMode, PhotoImportSchemaField } from "~/types/photoImport";
import { fieldIssues, fieldLabelKey, groupLevelIssues, issueKey } from "~/utils/photoImport";
import PhotoImportFieldRow from "~/components/photoImport/PhotoImportFieldRow.vue";

/**
 * One group of a draft: a child row of a list, the household or a member of a form, the document. Its fields, the
 * importer's messages that name no field of it, a possible duplicate (found by the importer's own rules, never by
 * the model), adding a field the model missed and removing the row.
 */
const props = defineProps<{
  mode: PhotoImportMode;
  group: PhotoImportGroup;
  /** 1-based number among the groups of its kind. */
  number: number;
  /** Row number of each group id (a duplicate inside the same list names the other row). */
  numbers: Record<string, number>;
  schema: PhotoImportSchemaField[];
  docTypeLabel?: string;
  selectedKey: string | null;
  disabled?: boolean;
}>();
const emit = defineEmits<{
  select: [field: PhotoImportField];
  set: [key: string, value: string];
  confirm: [key: string];
  clear: [key: string];
  addField: [spec: PhotoImportSchemaField];
  removeField: [key: string];
  remove: [];
}>();
const { t, te } = useI18n();

const title = computed(() => {
  if (props.group.kind === "child") return t("photoImport.group.child", { n: props.number });
  if (props.group.kind === "member") return t("photoImport.group.member", { n: props.number });
  if (props.group.kind === "household") return t("photoImport.group.household");
  return props.docTypeLabel || t("photoImport.group.document");
});
const removable = computed(() => props.group.kind === "child" || props.group.kind === "member");
const specOf = (key: string) => props.schema.find((spec) => spec.key === key) ?? null;
const labelOf = (key: string) => {
  const labelKey = fieldLabelKey(props.group.kind, key);
  return labelKey && te(labelKey) ? t(labelKey) : key;
};
const missing = computed(() => {
  const present = new Set(props.group.fields.map((field) => field.key));
  return props.schema.filter((spec) => !present.has(spec.key)).map((spec) => ({ value: spec.key, label: labelOf(spec.key) }));
});
function addField(key: string) {
  const spec = specOf(key);
  if (spec) emit("addField", spec);
}

const groupErrors = computed(() => groupLevelIssues(props.group, "errors"));
const groupWarnings = computed(() => groupLevelIssues(props.group, "warnings"));
const issueText = (code: string, field: string) => {
  const text = t(issueKey(props.mode, code), { code });
  return field && field !== "_row" ? `${labelOf(field)}: ${text}` : text;
};
const duplicate = computed(() => props.group.validation.duplicate ?? null);
const duplicateText = computed(() => {
  const found = duplicate.value;
  if (!found) return "";
  const by = found.by.map((reason) => (te(`orphans.import.duplicateBy.${reason}`) ? t(`orphans.import.duplicateBy.${reason}`) : reason)).join(", ");
  if (found.source === "file") return t("photoImport.group.duplicateInList", { n: (found.group_id && props.numbers[found.group_id]) || "?", by });
  return t("photoImport.group.duplicateExisting", { by });
});
</script>

<template>
  <section class="space-y-v2-12 rounded-v2-lg border border-v2-border p-v2-12" :data-testid="`photo-import-group-${group.id}`">
    <header class="flex flex-wrap items-center gap-v2-8">
      <h3 class="text-v2-body font-v2-strong text-v2-strong">{{ title }}</h3>
      <UiStatusBadge v-if="duplicate" family="problem" :icon="Copy" :label="t('photoImport.group.duplicate')" data-testid="photo-import-duplicate" />
      <UiIconButton v-if="removable" class="ms-auto" size="sm" variant="danger" :label="t('photoImport.group.remove', { name: title })" :disabled="disabled" data-testid="photo-import-remove-group" @click="emit('remove')">
        <Trash2 class="size-4" aria-hidden="true" />
      </UiIconButton>
    </header>

    <p v-if="duplicateText" class="text-v2-body-sm text-v2-problem" data-testid="photo-import-duplicate-text">{{ duplicateText }}</p>
    <ul v-if="groupErrors.length || groupWarnings.length" class="space-y-v2-4 text-v2-body-sm">
      <li v-for="(issue, i) in groupErrors" :key="`e${i}`" class="text-v2-problem" role="alert">{{ issueText(issue.code, issue.field) }}</li>
      <li v-for="(issue, i) in groupWarnings" :key="`w${i}`" class="text-v2-waiting">{{ issueText(issue.code, issue.field) }}</li>
    </ul>

    <p v-if="!group.fields.length" class="text-v2-body-sm text-v2-muted">{{ t("photoImport.group.noFields") }}</p>
    <div class="grid gap-v2-8 xl:grid-cols-2">
      <PhotoImportFieldRow
        v-for="field in group.fields"
        :key="field.key"
        :mode="mode"
        :kind="group.kind"
        :field="field"
        :spec="specOf(field.key)"
        :errors="fieldIssues(group.validation.errors, field.key)"
        :warnings="fieldIssues(group.validation.warnings, field.key)"
        :selected="selectedKey === `${group.id}:${field.key}`"
        :disabled="disabled"
        @select="emit('select', field)"
        @update:value="emit('set', field.key, $event)"
        @confirm="emit('confirm', field.key)"
        @clear="emit('clear', field.key)"
        @remove="emit('removeField', field.key)"
      />
    </div>

    <UiFormField v-if="missing.length" :label="t('photoImport.group.addField')" hide-label class="max-w-xs">
      <UiSelect :model-value="''" :options="missing" :placeholder="t('photoImport.group.addField')" size="sm" :disabled="disabled" data-testid="photo-import-add-field" @update:model-value="addField" />
    </UiFormField>
  </section>
</template>
