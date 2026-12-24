<script setup lang="ts">
import { computed } from "vue";
import type { NewOrphanDraft } from "~/utils/orphanCreate";
import { SCHOOL_TYPES, choiceOptions } from "~/utils/orphans";
import OrphanParentFields from "~/components/orphans/OrphanParentFields.vue";
import OrphanCareFields from "~/components/orphans/OrphanCareFields.vue";
import OrphanClassPreview from "~/components/orphans/OrphanClassPreview.vue";
import OrphanWorkerSelect from "~/components/orphans/OrphanWorkerSelect.vue";

// Step 3: the file itself — the parents (the class follows them), the care arrangement, school basics and the
// responsible worker. Everything else is filled in on the file later. A new file is a candidate: whether it joins the waiting list is
// sought is chosen in the accept decision (the server ignores a "waiting" wish on create), so there is no tick here.
defineProps<{ accepted: readonly string[] | null }>();
const draft = defineModel<NewOrphanDraft>("draft", { required: true });

const { t } = useI18n();
const school = computed({
  get: () => (draft.value.file.attends_school === null || draft.value.file.attends_school === undefined ? "" : draft.value.file.attends_school ? "1" : "0"),
  set: (value: string) => (draft.value.file.attends_school = value === "" ? null : value === "1"),
});
const worker = computed({
  get: () => draft.value.file.responsible_worker_id ?? null,
  set: (id: string | null) => (draft.value.file.responsible_worker_id = id),
});
</script>

<template>
  <div class="space-y-v2-24" data-testid="orphan-new-file">
    <UiSection :title="t('orphans.care.parents')" flush>
      <div class="grid grid-cols-1 gap-v2-16 lg:grid-cols-2">
        <div><h3 class="mb-v2-8 text-v2-body font-v2-strong">{{ t("orphans.care.father") }}</h3><OrphanParentFields v-model:form="draft.file" parent="father" /></div>
        <div><h3 class="mb-v2-8 text-v2-body font-v2-strong">{{ t("orphans.care.mother") }}</h3><OrphanParentFields v-model:form="draft.file" parent="mother" /></div>
      </div>
      <OrphanClassPreview class="mt-v2-16" :father="draft.file.father_status ?? 'unknown'" :mother="draft.file.mother_status ?? 'unknown'" :accepted="accepted" />
    </UiSection>

    <UiSection :title="t('orphans.care.title')">
      <OrphanCareFields v-model:form="draft.file" />
    </UiSection>

    <UiSection :title="t('orphans.education.title')">
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-3">
        <UiFormField :label="t('orphans.fields.attends_school')">
          <UiSelect v-model="school" :placeholder="t('orphans.form.unknown')" :options="[{ value: '1', label: t('common.yes') }, { value: '0', label: t('common.no') }]" />
        </UiFormField>
        <template v-if="school === '1'">
          <UiFormField :label="t('orphans.fields.school_type')">
            <UiSelect v-model="draft.file.school_type" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.schoolTypes', SCHOOL_TYPES)" />
          </UiFormField>
          <UiFormField :label="t('orphans.fields.grade')"><UiInput v-model="draft.file.grade" maxlength="30" /></UiFormField>
        </template>
      </div>
    </UiSection>

    <UiSection :title="t('orphans.new.programme')">
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('orphans.fields.responsible_worker')" :hint="t('orphans.new.workerHint')">
          <OrphanWorkerSelect v-model="worker" />
        </UiFormField>
        <p class="text-v2-body-sm text-v2-muted sm:pt-v2-24" data-testid="new-waiting-hint">{{ t("orphans.new.waitingHint") }}</p>
      </div>
    </UiSection>
  </div>
</template>
