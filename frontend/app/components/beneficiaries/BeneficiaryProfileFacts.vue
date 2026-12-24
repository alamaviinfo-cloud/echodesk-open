<script setup lang="ts">
import { computed } from "vue";
import type { Beneficiary } from "~/types";
import type { FieldSaver } from "~/composables/useRecordFieldSave";
import RecordFact from "~/components/record/RecordFact.vue";
import { DOC_TYPES, GENDERS, MARITAL, VULNS } from "~/utils/beneficiaryForm";

/**
 * A beneficiary's facts on the Summary tab, each editable in place for people with `beneficiaries.edit`.
 * `group` picks the main facts or the identity block. A sensitive value the server hid (`sensitive_hidden`, no
 * `view_sensitive`) stays hidden and is never offered for editing: an edit would write over a value nobody saw.
 */
const props = defineProps<{
  beneficiary: Beneficiary;
  group: "profile" | "identity";
  canEdit: boolean;
  saveField?: FieldSaver;
}>();

// Literal class names, so the Tailwind scan finds them: a fact is a quiet label beside its value.
const ROW = "flex items-baseline gap-v2-16 border-b border-v2-border py-v2-12";
const TERM = "w-32 shrink-0 text-v2-body-sm text-v2-muted";
const VALUE = "min-w-0 text-v2-body text-v2-strong";

const { t, te } = useI18n();
const fmt = useFormat();
const b = computed(() => props.beneficiary);
const hidden = computed(() => !!b.value.sensitive_hidden);
const editable = computed(() => props.canEdit && !!props.saveField);
const editableSensitive = computed(() => editable.value && !hidden.value);

function label(prefix: string, value: string | undefined | null): string {
  if (!value) return "—";
  const key = `beneficiaries.${prefix}_${value}`;
  return te(key) ? t(key) : value;
}
function choices(prefix: string, values: readonly string[], blank = true) {
  const list = values.map((value) => ({ value, label: label(prefix, value) }));
  return blank ? [{ value: "", label: "—" }, ...list] : list;
}
function saver(field: string, name: string) {
  return (value: string) => props.saveField!(field, value === "" && field === "date_of_birth" ? null : value, name);
}

// A person opened from an assessment roster carries the roster's relation code ("child"); typed relations stay as typed.
const relationLabel = computed(() => {
  const relation = b.value.relation;
  if (!relation) return "—";
  const key = `assessments.choices.member_relation.${relation}`;
  return te(key) ? t(key) : relation;
});
const vulnerabilityLabel = computed(() => (b.value.vulnerability && b.value.vulnerability !== "none" ? label("vuln", b.value.vulnerability) : "—"));
const common = { rowClass: ROW, termClass: TERM, valueClass: VALUE };
</script>

<template>
  <dl v-if="group === 'profile'" class="grid grid-cols-1 gap-x-v2-32 sm:grid-cols-2" data-testid="beneficiary-facts">
    <RecordFact v-bind="common" :label="t('beneficiaries.gender')" :display="label('g', b.gender)" :value="b.gender" type="select" :options="choices('g', GENDERS)" :editable="editable" :save="saver('gender', t('beneficiaries.gender'))" />
    <!-- A person opened from an assessment roster has only a birth year: the age is then about, shown as "~". -->
    <div v-if="!b.date_of_birth && b.birth_year" :class="ROW" data-testid="beneficiary-birth-year">
      <dt :class="TERM">{{ t("beneficiaries.birthYear") }}</dt>
      <dd :class="VALUE">{{ b.birth_year }}</dd>
    </div>
    <RecordFact v-else v-bind="common" :label="t('beneficiaries.dob')" :display="fmt.date(b.date_of_birth)" :value="b.date_of_birth" type="date" :editable="editable" :save="saver('date_of_birth', t('beneficiaries.dob'))" />
    <div :class="ROW">
      <dt :class="TERM">{{ t("beneficiaries.age") }}</dt>
      <dd v-if="b.age_estimated && b.age !== null" :class="VALUE" data-testid="beneficiary-age-estimated">
        <span aria-hidden="true">~</span>{{ b.age }}<span class="sr-only"> ({{ t("beneficiaries.ageEstimated") }})</span>
      </dd>
      <dd v-else :class="VALUE">{{ b.age ?? "—" }}</dd>
    </div>
    <RecordFact v-bind="common" :label="t('beneficiaries.community')" :display="b.community" :value="b.community" :editable="editable" :save="saver('community', t('beneficiaries.community'))" />
    <RecordFact v-bind="common" :label="t('beneficiaries.vulnerability')" :display="vulnerabilityLabel" :value="b.vulnerability || 'none'" type="select" :options="choices('vuln', VULNS, false)" :editable="editableSensitive" :save="saver('vulnerability', t('beneficiaries.vulnerability'))">
      <UiHiddenValue v-if="hidden" />
    </RecordFact>
    <div :class="ROW">
      <dt :class="TERM">{{ t("beneficiaries.relation") }}</dt>
      <dd :class="VALUE" data-testid="beneficiary-relation">{{ relationLabel }}</dd>
    </div>
    <RecordFact v-if="b.marital_status || editable" v-bind="common" :label="t('beneficiaries.maritalStatus')" :display="label('ms', b.marital_status)" :value="b.marital_status" type="select" :options="choices('ms', MARITAL)" :editable="editable" :save="saver('marital_status', t('beneficiaries.maritalStatus'))" />
    <RecordFact v-if="b.language || editable" v-bind="common" :label="t('beneficiaries.language')" :display="b.language" :value="b.language" :editable="editable" :save="saver('language', t('beneficiaries.language'))" />
  </dl>
  <dl v-else data-testid="beneficiary-identity">
    <RecordFact v-if="b.document_type || editable" v-bind="common" :label="t('beneficiaries.documentType')" :display="label('doc', b.document_type)" :value="b.document_type" type="select" :options="choices('doc', DOC_TYPES)" :editable="editable" :save="saver('document_type', t('beneficiaries.documentType'))" />
    <RecordFact v-bind="common" :label="t('beneficiaries.nationalId')" :display="b.national_id_number" :value="b.national_id_number" :editable="editableSensitive" :save="saver('national_id_number', t('beneficiaries.nationalId'))">
      <UiHiddenValue v-if="hidden" />
    </RecordFact>
    <RecordFact v-bind="common" :label="t('beneficiaries.phone')" :display="b.phone" :value="b.phone" type="tel" :editable="editableSensitive" :save="saver('phone', t('beneficiaries.phone'))">
      <UiHiddenValue v-if="hidden" />
    </RecordFact>
  </dl>
</template>
