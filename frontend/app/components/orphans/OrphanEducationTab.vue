<script setup lang="ts">
import { computed } from "vue";
import { Pencil } from "lucide-vue-next";
import type { OrphanDetail } from "~/types/orphans";
import type { EditGroup } from "~/utils/orphanEdit";
import OrphanFactList, { type OrphanFact } from "~/components/orphans/OrphanFactList.vue";

// Education: school or not (and why not), type, grade, attendance, how it goes, extra courses, costs, the teacher's
// note. The report card and student certificate are in Documents; the school's name is behind the identity lock.
const props = defineProps<{ orphan: OrphanDetail }>();
const emit = defineEmits<{ edit: [group: EditGroup] }>();

const { t } = useI18n();
const word = (prefix: string, value: string | null | undefined) => (value ? t(`${prefix}.${value}`) : "");

const facts = computed<OrphanFact[]>(() => {
  const o = props.orphan;
  const attends = o.attends_school === null ? "" : t(o.attends_school ? "common.yes" : "common.no");
  const facts: OrphanFact[] = [{ label: t("orphans.fields.attends_school"), value: attends, testid: "fact-attends" }];
  if (o.attends_school === false) facts.push({ label: t("orphans.fields.not_attending_reason"), value: word("orphans.notAttending", o.not_attending_reason) });
  if (o.attends_school) {
    facts.push(
      { label: t("orphans.fields.school_type"), value: word("orphans.schoolTypes", o.school_type) },
      { label: t("orphans.fields.grade"), value: o.grade },
      { label: t("orphans.fields.attendance"), value: word("orphans.attendance", o.attendance) },
      { label: t("orphans.fields.performance"), value: word("orphans.performance", o.performance) },
    );
  }
  facts.push(
    { label: t("orphans.fields.extra_courses"), value: o.extra_courses },
    { label: t("orphans.fields.school_costs"), value: o.school_costs },
    { label: t("orphans.fields.teacher_note"), value: o.teacher_note, wide: true },
  );
  return facts;
});
</script>

<template>
  <UiSection :title="t('orphans.education.title')" flush data-testid="orphan-education-tab">
    <template v-if="orphan.can.edit" #action>
      <UiButton size="sm" variant="outline" data-testid="edit-education" @click="emit('edit', 'education')"><Pencil class="size-4" aria-hidden="true" /> {{ t("common.edit") }}</UiButton>
    </template>
    <OrphanFactList :items="facts" />
  </UiSection>
</template>
