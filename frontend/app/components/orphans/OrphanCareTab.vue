<script setup lang="ts">
import { computed } from "vue";
import { Pencil } from "lucide-vue-next";
import type { OrphanDetail } from "~/types/orphans";
import type { EditGroup } from "~/utils/orphanEdit";
import { classWords, parentDetailsShown } from "~/utils/orphans";
import OrphanFactList, { type OrphanFact } from "~/components/orphans/OrphanFactList.vue";

// Orphanhood and care: each parent apart (status, date, cause, evidence, verification; how long missing), the class
// the server computed, and the care arrangement. Care changes are kept with their reason (History).
const props = defineProps<{ orphan: OrphanDetail }>();
const emit = defineEmits<{ edit: [group: EditGroup] }>();

const { t } = useI18n();
const fmt = useFormat();
const word = (prefix: string, value: string | null | undefined) => (value ? t(`${prefix}.${value}`) : "");

function parent(side: "father" | "mother"): OrphanFact[] {
  const o = props.orphan;
  const status = o[`${side}_status`];
  const facts: OrphanFact[] = [
    { label: t(`orphans.fields.${side}_name`), value: o[`${side}_name`], testid: `${side}-name-fact` },
    { label: t(`orphans.fields.${side}_status`), value: word("orphans.parentStatus", status), testid: `${side}-status-fact` },
  ];
  if (!parentDetailsShown(status)) return facts;
  const months = o[`${side}_missing_months`];
  const date = o[`${side}_status_date`];
  const year = o[`${side}_status_year`];
  // A year-only date (an old list knew only "2015") is shown as the year, never as a day.
  const when = date ? fmt.date(date) : year ? t("orphans.care.yearOnly", { year }) : "";
  facts.push(
    { label: t(`orphans.fields.${side}_status_date`), value: when + (months !== null ? ` · ${t("orphans.care.missingFor", { n: months })}` : ""), testid: `${side}-date-fact` },
    { label: t(`orphans.fields.${side}_cause`), value: word("orphans.causes", o[`${side}_cause`]) },
    { label: t(`orphans.fields.${side}_evidence`), value: word("orphans.evidence", o[`${side}_evidence`]) },
    { label: t(`orphans.fields.${side}_verification`), value: word("orphans.verification", o[`${side}_verification`]) },
  );
  return facts;
}

const care = computed<OrphanFact[]>(() => {
  const o = props.orphan;
  return [
    { label: t("orphans.fields.lives_with"), value: word("orphans.livesWith", o.lives_with) },
    { label: t("orphans.fields.legal_representative"), value: word("orphans.legalRep", o.legal_representative) },
    { label: t("orphans.fields.caregiver_name"), value: o.caregiver_name },
    { label: t("orphans.fields.caregiver_relation"), value: o.caregiver_relation },
    { label: t("orphans.fields.caregiver_birth_year"), value: o.caregiver_birth_year === null ? "" : String(o.caregiver_birth_year) },
    { label: t("orphans.fields.caregiver_phone"), value: o.caregiver_phone },
    { label: t("orphans.fields.caregiver_work"), value: word("orphans.work", o.caregiver_work) },
  ];
});
</script>

<template>
  <div class="space-y-v2-24" data-testid="orphan-care-tab">
    <UiSection :title="t('orphans.care.parents')" flush>
      <template v-if="orphan.can.edit" #action>
        <UiButton size="sm" variant="outline" data-testid="edit-parents" @click="emit('edit', 'parents')"><Pencil class="size-4" aria-hidden="true" /> {{ t("common.edit") }}</UiButton>
      </template>
      <div class="rounded-v2-md border border-v2-border bg-v2-subtle p-v2-12" data-testid="care-class">
        <p class="text-v2-caption text-v2-muted">{{ t("orphans.fields.orphan_class") }}</p>
        <p class="text-v2-title-sm font-v2-strong text-v2-strong">{{ classWords(t, orphan.orphan_class, orphan.classes) }}</p>
        <p v-if="orphan.orphan_class !== 'none' && !orphan.class_accepted" class="mt-v2-4 text-v2-body-sm text-v2-waiting">{{ t("orphans.classPreview.notAccepted") }}</p>
      </div>
      <div class="mt-v2-16 grid grid-cols-1 gap-v2-24 lg:grid-cols-2">
        <div><h3 class="mb-v2-8 text-v2-body font-v2-strong">{{ t("orphans.care.father") }}</h3><OrphanFactList :items="parent('father')" /></div>
        <div><h3 class="mb-v2-8 text-v2-body font-v2-strong">{{ t("orphans.care.mother") }}</h3><OrphanFactList :items="parent('mother')" /></div>
      </div>
    </UiSection>
    <UiSection :title="t('orphans.care.title')" :description="t('orphans.care.historyNote')">
      <template v-if="orphan.can.edit" #action>
        <UiButton size="sm" variant="outline" data-testid="edit-care" @click="emit('edit', 'care')"><Pencil class="size-4" aria-hidden="true" /> {{ t("common.edit") }}</UiButton>
      </template>
      <OrphanFactList :items="care" />
    </UiSection>
  </div>
</template>
