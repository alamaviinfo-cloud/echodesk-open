<script setup lang="ts">
import { computed } from "vue";
import type { Volunteer } from "~/types";
import type { FieldSaver } from "~/composables/useRecordFieldSave";
import RecordFact from "~/components/record/RecordFact.vue";

/**
 * One group of a volunteer's facts on the Summary tab, each editable in place for people with
 * `volunteers.edit`. The ID number is offered only to people who see it (`volunteers.view_sensitive`: the server blanks
 * it and drops it from a save otherwise); the date of birth is never edited here, it goes through the identity check.
 */
const props = defineProps<{
  volunteer: Volunteer;
  section: "personal" | "address" | "emergency";
  canEdit: boolean;
  saveField?: FieldSaver;
}>();

// Literal class names, so the Tailwind scan finds them: a fact is a quiet label above its value in a narrow card.
const ROW = "flex flex-col gap-v2-4 border-b border-v2-border py-v2-8 last:border-b-0";
const TERM = "text-v2-body-sm text-v2-muted";
const VALUE = "min-w-0 text-v2-body text-v2-strong";
const common = { rowClass: ROW, termClass: TERM, valueClass: VALUE };

const { t } = useI18n();
const fmt = useFormat();
const charity = useCharity();
const v = computed(() => props.volunteer);
const editable = computed(() => props.canEdit && !!props.saveField);
const sensitiveHidden = computed(() => !charity.hasPermission("volunteers.view_sensitive"));
// The date of birth decides who counts as a minor: shown to the people who verify it or see sensitive fields.
const dobHidden = computed(() => sensitiveHidden.value && !charity.hasPermission("volunteers.verify_dob"));

const GENDERS = ["male", "female", "other", "prefer_not_to_say"] as const;
const GENDER_KEY: Record<(typeof GENDERS)[number], string> = {
  male: "volunteers.genderMale",
  female: "volunteers.genderFemale",
  other: "volunteers.genderOther",
  prefer_not_to_say: "volunteers.genderPreferNotToSay",
};
const genderOptions = computed(() => [{ value: "", label: "—" }, ...GENDERS.map((value) => ({ value, label: t(GENDER_KEY[value]) }))]);
const genderLabel = computed(() => {
  const gender = v.value.gender as (typeof GENDERS)[number] | "";
  return gender ? (GENDER_KEY[gender] ? t(GENDER_KEY[gender]) : gender) : "—";
});

const saver = (field: string, label: string) => (value: string) => props.saveField!(field, value, label);
</script>

<template>
  <dl v-if="section === 'personal'" class="grid grid-cols-1 gap-x-v2-24 sm:grid-cols-2" data-testid="volunteer-facts-personal">
    <RecordFact v-bind="common" :label="t('volunteers.firstName')" :display="v.first_name" :value="v.first_name" required :editable="editable" :save="saver('first_name', t('volunteers.firstName'))" />
    <RecordFact v-bind="common" :label="t('volunteers.lastName')" :display="v.last_name" :value="v.last_name" required :editable="editable" :save="saver('last_name', t('volunteers.lastName'))" />
    <RecordFact v-bind="common" :label="t('volunteers.email')" :display="v.email" :value="v.email" required :editable="editable" :save="saver('email', t('volunteers.email'))" />
    <RecordFact v-bind="common" :label="t('volunteers.phone')" :display="v.phone" :value="v.phone" type="tel" :editable="editable" :save="saver('phone', t('volunteers.phone'))" />
    <RecordFact v-bind="common" :label="t('volunteers.gender')" :display="genderLabel" :value="v.gender" type="select" :options="genderOptions" :editable="editable" :save="saver('gender', t('volunteers.gender'))" />
    <RecordFact v-bind="common" :label="t('volunteers.nationality')" :display="v.nationality" :value="v.nationality" :editable="editable" :save="saver('nationality', t('volunteers.nationality'))" />
    <RecordFact v-bind="common" :label="t('volunteers.dateOfBirth')" :display="fmt.date(v.date_of_birth)">
      <UiHiddenValue v-if="dobHidden" />
    </RecordFact>
    <RecordFact v-bind="common" :label="t('volunteers.idNumber')" :display="v.national_id_number" :value="v.national_id_number" :editable="editable && !sensitiveHidden" :save="saver('national_id_number', t('volunteers.idNumber'))">
      <UiHiddenValue v-if="sensitiveHidden" />
    </RecordFact>
  </dl>

  <dl v-else-if="section === 'address'" class="grid grid-cols-1 gap-x-v2-24 sm:grid-cols-2" data-testid="volunteer-facts-address">
    <RecordFact v-bind="common" class="sm:col-span-2" :label="t('volunteers.addressLine1')" :display="v.address_line1" :value="v.address_line1" :editable="editable" :save="saver('address_line1', t('volunteers.addressLine1'))" />
    <RecordFact v-bind="common" class="sm:col-span-2" :label="t('volunteers.addressLine2')" :display="v.address_line2" :value="v.address_line2" :editable="editable" :save="saver('address_line2', t('volunteers.addressLine2'))" />
    <RecordFact v-bind="common" :label="t('volunteers.city')" :display="v.city" :value="v.city" :editable="editable" :save="saver('city', t('volunteers.city'))" />
    <RecordFact v-bind="common" :label="t('volunteers.state')" :display="v.state" :value="v.state" :editable="editable" :save="saver('state', t('volunteers.state'))" />
    <RecordFact v-bind="common" :label="t('volunteers.postcode')" :display="v.postcode" :value="v.postcode" :editable="editable" :save="saver('postcode', t('volunteers.postcode'))" />
    <RecordFact v-bind="common" :label="t('volunteers.country')" :display="v.country" :value="v.country" :editable="editable" :save="saver('country', t('volunteers.country'))" />
  </dl>

  <dl v-else class="space-y-0" data-testid="volunteer-facts-emergency">
    <RecordFact v-bind="common" :label="t('volunteers.contactName')" :display="v.emergency_contact_name" :value="v.emergency_contact_name" :editable="editable" :save="saver('emergency_contact_name', t('volunteers.contactName'))" />
    <RecordFact v-bind="common" :label="t('volunteers.relation')" :display="v.emergency_contact_relation" :value="v.emergency_contact_relation" :editable="editable" :save="saver('emergency_contact_relation', t('volunteers.relation'))" />
    <RecordFact v-bind="common" :label="t('volunteers.contactPhone')" :display="v.emergency_contact_phone" :value="v.emergency_contact_phone" type="tel" :editable="editable" :save="saver('emergency_contact_phone', t('volunteers.contactPhone'))" />
  </dl>
</template>
