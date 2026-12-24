<script setup lang="ts">
import { computed, ref } from "vue";
import { Pencil } from "lucide-vue-next";
import type { OrphanCustomField, OrphanDetail } from "~/types/orphans";
import { bySection, displayValue } from "~/utils/orphanCustomFields";
import { useOrphans } from "~/composables/useOrphans";
import OrphanFactList, { type OrphanFact } from "~/components/orphans/OrphanFactList.vue";
import OrphanCustomForm, { type CustomSave } from "~/components/orphans/custom/OrphanCustomForm.vue";

// The organization's own non-sensitive fields on the file's summary, one block per section ("More information"
// without one). Household fields are shared by the siblings. The sensitive ones live in the identity panel.
const props = defineProps<{ orphan: OrphanDetail; fields: OrphanCustomField[] }>();
const emit = defineEmits<{ saved: [next: OrphanDetail] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const fmt = useFormat();
const orphans = useOrphans();
const editing = ref(false);
const busy = ref(false);

const shown = computed(() => props.fields.filter((f) => !f.retired && !f.sensitive));
const groups = computed(() =>
  bySection(shown.value).map(({ section, fields }) => ({
    title: section || t("orphanFields.values.defaultSection"),
    facts: fields.map((field): OrphanFact => {
      const store = field.target === "household" ? props.orphan.household_custom : props.orphan.custom;
      const value = displayValue(field, store?.[field.key], t, (v) => fmt.date(v));
      const missing = field.required && props.orphan.custom_missing?.includes(field.key);
      return {
        label: field.target === "household" ? `${field.label} (${t("orphanFields.targets.household")})` : field.label,
        value: missing ? t("orphanFields.values.required") : value,
        wide: field.field_type === "long_text",
        testid: `custom-fact-${field.key}`,
      };
    }),
  })),
);

async function save(patch: CustomSave) {
  const body = {
    ...(Object.keys(patch.custom).length ? { custom: patch.custom } : {}),
    ...(Object.keys(patch.household_custom).length ? { household_custom: patch.household_custom } : {}),
  };
  if (!Object.keys(body).length) return (editing.value = false);
  busy.value = true;
  try {
    const next = await orphans.update(props.orphan.id, body);
    editing.value = false;
    toast.success(t("orphans.edit.saved"));
    emit("saved", next);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <UiSection v-if="shown.length" :title="t('orphanFields.values.title')" data-testid="orphan-custom">
    <template v-if="orphan.can.edit && !editing" #action>
      <UiButton size="sm" variant="outline" data-testid="edit-custom" @click="editing = true"><Pencil class="size-4" aria-hidden="true" /> {{ t("common.edit") }}</UiButton>
    </template>
    <OrphanCustomForm v-if="editing" :fields="shown" :file="orphan.custom ?? {}" :household="orphan.household_custom ?? {}" :busy="busy" @save="save" @cancel="editing = false" />
    <div v-else class="space-y-v2-16">
      <div v-for="group in groups" :key="group.title">
        <h4 v-if="groups.length > 1" class="mb-v2-8 text-v2-body-sm font-semibold text-v2-text">{{ group.title }}</h4>
        <OrphanFactList :items="group.facts" />
      </div>
    </div>
  </UiSection>
</template>
