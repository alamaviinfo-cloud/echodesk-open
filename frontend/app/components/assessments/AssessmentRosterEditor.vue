<script setup lang="ts">
import { Plus } from "lucide-vue-next";
import { emptyMember, MAX_MEMBERS, type FormErrors, type MemberRow } from "~/utils/assessments/form";
import AssessmentRosterRow, { type ExistingMember } from "~/components/assessments/AssessmentRosterRow.vue";

/** The household's people: rows to add, edit and remove; at most 40, as the server allows. */
const props = defineProps<{ modelValue: MemberRow[]; existing: ExistingMember[]; errors: FormErrors; thisYear: number }>();
const emit = defineEmits<{ "update:modelValue": [rows: MemberRow[]] }>();
const { t } = useI18n();

const add = () => emit("update:modelValue", [...props.modelValue, emptyMember()]);
const update = (index: number, row: MemberRow) => emit("update:modelValue", props.modelValue.map((r, i) => (i === index ? row : r)));
const remove = (index: number) => emit("update:modelValue", props.modelValue.filter((_, i) => i !== index));
</script>

<template>
  <div class="space-y-v2-12" data-testid="assessment-roster">
    <p v-if="!modelValue.length" class="text-sm text-v2-muted">{{ t("assessments.roster.empty") }}</p>
    <ol v-else class="space-y-v2-12">
      <AssessmentRosterRow
        v-for="(row, index) in modelValue"
        :key="row.key"
        :row="row"
        :index="index"
        :existing="existing"
        :errors="errors"
        :this-year="thisYear"
        @update="update(index, $event)"
        @remove="remove(index)"
      />
    </ol>
    <p v-if="errors.members" class="text-xs font-medium text-destructive" role="alert">{{ t(errors.members) }}</p>
    <UiButton variant="outline" class="min-h-11" :disabled="modelValue.length >= MAX_MEMBERS" data-testid="roster-add" @click="add">
      <Plus class="size-4" aria-hidden="true" /> {{ t("assessments.roster.add") }}
    </UiButton>
  </div>
</template>
