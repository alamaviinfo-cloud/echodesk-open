<script setup lang="ts">
import { computed } from "vue";
import { Trash2 } from "lucide-vue-next";
import { CHOICES } from "~/utils/assessments/choices";
import { renamed, showsYouthNeeds, type FormErrors, type MemberRow } from "~/utils/assessments/form";
import AssessmentChoiceChips from "~/components/assessments/AssessmentChoiceChips.vue";

export interface ExistingMember {
  id: string;
  name: string;
}

/**
 * One person of the household. With the household's people at hand the row can name one of them ("Registered person")
 * or say it is a new person; left on "Match automatically", the server links an exact match or asks for a review.
 * A row whose name was changed asks who it is. Left open, the server keeps the person when the name is only corrected,
 * takes a clearly different name for someone new, and leaves anything between for a decision.
 */
const props = defineProps<{ row: MemberRow; index: number; existing: ExistingMember[]; errors: FormErrors; thisYear: number }>();
const emit = defineEmits<{ update: [row: MemberRow]; remove: [] }>();
const { t } = useI18n();
const NEW = "__new";

const set = <K extends keyof MemberRow>(key: K, value: MemberRow[K]) => emit("update", { ...props.row, [key]: value });
const errorOf = (field: string) => {
  const key = props.errors[`member.${props.row.key}.${field}`];
  return key ? t(key) : undefined;
};
const personValue = computed(() => props.row.beneficiary_id ?? (props.row.create_new ? NEW : ""));
const asks = computed(() => renamed(props.row));
const personOptions = computed(() => [
  { value: "", label: t("assessments.roster.autoMatch") },
  ...props.existing.map((m) => ({ value: m.id, label: m.name })),
  { value: NEW, label: t(asks.value ? "assessments.roster.someoneNew" : "assessments.roster.newPerson") },
]);
const choiceOptions = (name: "member_relation" | "school_work") => CHOICES[name].map((key) => ({ value: key, label: t(`assessments.choices.${name}.${key}`) }));
const youth = computed(() => showsYouthNeeds(props.row, props.thisYear));

function setPerson(value: string) {
  emit("update", { ...props.row, beneficiary_id: value && value !== NEW ? value : null, create_new: value === NEW });
}
</script>

<template>
  <li class="space-y-v2-12 rounded-v2-md border border-v2-border bg-v2-surface p-v2-12" :data-testid="`roster-row-${index}`">
    <div class="flex items-center gap-v2-8">
      <p class="flex-1 text-sm font-semibold">{{ t("assessments.roster.person", { n: index + 1 }) }}</p>
      <UiIconButton :label="t('assessments.roster.remove')" @click="emit('remove')"><Trash2 class="size-4" /></UiIconButton>
    </div>
    <div class="grid gap-v2-12 sm:grid-cols-2">
      <UiFormField :label="t('assessments.fields.given_name')" required :error="errorOf('given_name')">
        <UiInput :model-value="row.given_name" autocomplete="off" @update:model-value="set('given_name', String($event ?? ''))" />
      </UiFormField>
      <UiFormField :label="t('assessments.fields.family_name')">
        <UiInput :model-value="row.family_name" autocomplete="off" @update:model-value="set('family_name', String($event ?? ''))" />
      </UiFormField>
      <UiFormField :label="t('assessments.fields.birth_year')" :error="errorOf('birth_year')">
        <UiNumberInput :model-value="row.birth_year || null" :grouping="false" :decimals="0" :pad-decimals="false" class="max-w-[8rem]" @update:model-value="set('birth_year', $event ?? '')" />
      </UiFormField>
      <UiFormField :label="t('assessments.fields.gender')">
        <AssessmentChoiceChips :model-value="row.gender" set="gender" @update:model-value="set('gender', String($event))" />
      </UiFormField>
      <UiFormField :label="t('assessments.fields.relation')">
        <UiSelect :model-value="row.relation" :options="choiceOptions('member_relation')" :placeholder="t('assessments.form.choose')" @update:model-value="set('relation', String($event ?? ''))" />
      </UiFormField>
      <UiFormField :label="t('assessments.fields.school_work')">
        <UiSelect :model-value="row.school_work" :options="choiceOptions('school_work')" :placeholder="t('assessments.form.choose')" @update:model-value="set('school_work', String($event ?? ''))" />
      </UiFormField>
      <UiFormField v-if="existing.length" :label="t(asks ? 'assessments.roster.samePerson' : 'assessments.roster.registryPerson')" :hint="t(asks ? 'assessments.roster.samePersonHint' : 'assessments.roster.registryHint')" class="sm:col-span-2">
        <UiSelect :model-value="personValue" :options="personOptions" @update:model-value="setPerson(String($event ?? ''))" />
      </UiFormField>
      <template v-if="youth">
        <UiFormField :label="t('assessments.fields.needs')" class="sm:col-span-2">
          <AssessmentChoiceChips :model-value="row.needs" set="empowerment" multiple @update:model-value="set('needs', $event as string[])" />
        </UiFormField>
        <UiFormField v-if="row.needs.includes('vocational_training')" :label="t('assessments.fields.vocational_field')">
          <UiInput :model-value="row.vocational_field" autocomplete="off" @update:model-value="set('vocational_field', String($event ?? ''))" />
        </UiFormField>
      </template>
    </div>
  </li>
</template>
