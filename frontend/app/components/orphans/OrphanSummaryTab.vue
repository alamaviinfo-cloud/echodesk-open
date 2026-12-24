<script setup lang="ts">
import { computed } from "vue";
import { Lock, Pencil } from "lucide-vue-next";
import type { OrphanDetail } from "~/types/orphans";
import type { EditGroup } from "~/utils/orphanEdit";
import { classWords } from "~/utils/orphans";
import OrphanFactList, { type OrphanFact } from "~/components/orphans/OrphanFactList.vue";
import OrphanIdentityPanel from "~/components/orphans/OrphanIdentityPanel.vue";
import OrphanHouseholdSection from "~/components/orphans/OrphanHouseholdSection.vue";
import OrphanScorePanel from "~/components/orphans/OrphanScorePanel.vue";
import OrphanCustomSection from "~/components/orphans/custom/OrphanCustomSection.vue";
import { useOrphanCustomFields } from "~/composables/useOrphanCustomFields";
import { ageText } from "~/utils/date";

// The summary: the file and the child at a glance, the identity behind its lock, the household and what is still
// missing, and the child as a person. Each group has its own edit window.
const props = defineProps<{ orphan: OrphanDetail }>();
const emit = defineEmits<{ edit: [group: EditGroup]; saved: [next: OrphanDetail] }>();
// The organization's own fields (read once for the file).
const { fields: customFields } = useOrphanCustomFields();

const { t } = useI18n();
const fmt = useFormat();
const date = (value: string | null) => (value ? fmt.date(value) : "");
const word = (prefix: string, value: string | null | undefined) => (value ? t(`${prefix}.${value}`) : "");

const fileFacts = computed<OrphanFact[]>(() => {
  const o = props.orphan;
  // Every group the child is in (a double orphan is also paternal); accepted when any of them is.
  const cls = classWords(t, o.orphan_class, o.classes) + (o.orphan_class !== "none" && !o.class_accepted ? ` (${t("orphans.summary.classNotAccepted")})` : "");
  const facts: OrphanFact[] = [
    { label: t("orphans.fields.file_number"), value: o.file_number, testid: "fact-file-number" },
    { label: t("orphans.fields.orphan_class"), value: cls, testid: "fact-class" },
  ];
  // Only a file that came from an older list has these.
  if (o.legacy_code) facts.push({ label: t("orphans.fields.legacy_code"), value: o.legacy_code });
  if (o.source_partner) facts.push({ label: t("orphans.fields.source_partner"), value: o.source_partner, testid: "fact-source-partner" });
  if (o.source_period) facts.push({ label: t("orphans.fields.source_period"), value: o.source_period, testid: "fact-source-period" });
  if (o.fiqh_orphan !== null) facts.push({ label: t("orphans.summary.fiqh"), value: `${t(o.fiqh_orphan ? "common.yes" : "common.no")} · ${o.fiqh_note}`, wide: true });
  return facts;
});

const programFacts = computed<OrphanFact[]>(() => {
  const o = props.orphan;
  const reason = o.status_reason ? t(`orphans.reasons.${o.status_reason}`) : "";
  const exit = [date(o.planned_exit_date), word("orphans.exitRoutes", o.planned_exit_route)].filter(Boolean).join(" · ");
  return [
    { label: t("orphans.list.status"), value: [word("orphans.statuses", o.status), reason].filter(Boolean).join(" · ") },
    { label: t("orphans.fields.intake_date"), value: date(o.intake_date) },
    { label: t("orphans.fields.responsible_worker"), value: o.responsible_worker?.name ?? "" },
    { label: t("orphans.fields.next_visit_date"), value: date(o.next_visit_date) },
    { label: t("orphans.fields.planned_exit_date"), value: exit },
    { label: t("orphans.fields.on_waiting_list"), value: o.on_waiting_list ? t("orphans.list.days", { n: o.waiting_days ?? 0 }, o.waiting_days ?? 0) : t("common.no"), testid: "fact-waiting" },
  ];
});

const childFacts = computed<OrphanFact[]>(() => {
  const o = props.orphan;
  const birth = o.birth_date ? `${date(o.birth_date)}${o.birth_date_estimated ? ` (${t("orphans.summary.estimated")})` : ""}` : "";
  const age = o.age === null ? "" : t("orphans.new.age", { n: ageText(o.age, o.age_estimated) }) + (o.age_in_intake_range === false ? ` (${t("orphans.summary.outsideIntake")})` : "");
  return [
    { label: t("orphans.fields.child_name"), value: o.full_name },
    { label: t("orphans.fields.child_gender"), value: word("orphans.genders", o.gender) },
    { label: t("orphans.fields.child_date_of_birth"), value: birth },
    { label: t("orphans.fields.age"), value: age, testid: "fact-age" },
    { label: t("orphans.fields.mother_tongue"), value: o.mother_tongue },
    { label: t("orphans.fields.languages"), value: o.languages.join(", ") },
    { label: t("orphans.fields.child_notes"), value: o.child_notes, wide: true, testid: "fact-child-notes" },
  ];
});

const personal = computed<OrphanFact[]>(() =>
  (["hobbies", "favourite_subjects", "talents", "dream"] as const).map((key): OrphanFact => ({ label: t(`orphans.fields.${key}`), value: props.orphan[key] }))
    .concat([{ label: t("orphans.fields.own_words"), value: props.orphan.own_words, wide: true }]));
</script>

<template>
  <div class="space-y-v2-24" data-testid="orphan-summary">
    <UiSection :title="t('orphans.summary.file')" flush><OrphanFactList :items="fileFacts" /></UiSection>
    <UiSection :title="t('orphans.summary.programme')">
      <template v-if="orphan.can.edit" #action>
        <UiButton size="sm" variant="outline" data-testid="edit-programme" @click="emit('edit', 'programme')"><Pencil class="size-4" aria-hidden="true" /> {{ t("common.edit") }}</UiButton>
      </template>
      <OrphanFactList :items="programFacts" />
    </UiSection>
    <OrphanScorePanel :orphan-id="orphan.id" :summary="orphan.score ?? null" />
    <UiSection :title="t('orphans.summary.child')">
      <template v-if="orphan.can.edit" #action>
        <UiButton size="sm" variant="outline" data-testid="edit-child" @click="emit('edit', 'child')"><Pencil class="size-4" aria-hidden="true" /> {{ t("common.edit") }}</UiButton>
      </template>
      <OrphanFactList :items="childFacts" />
    </UiSection>
    <OrphanIdentityPanel v-if="orphan.can.identity" :orphan-id="orphan.id" :can-edit="orphan.can.edit" :custom-fields="customFields" />
    <UiSection v-else :title="t('orphans.identity.title')" data-testid="orphan-identity-locked">
      <p class="flex items-center gap-v2-8 text-v2-body-sm text-v2-muted"><Lock class="size-4 shrink-0" aria-hidden="true" /> {{ t("orphans.identity.noPermission") }}</p>
    </UiSection>
    <OrphanHouseholdSection :orphan="orphan" />
    <OrphanCustomSection :orphan="orphan" :fields="customFields" @saved="emit('saved', $event)" />
    <UiSection :title="t('orphans.summary.personal')">
      <template v-if="orphan.can.edit" #action>
        <UiButton size="sm" variant="outline" data-testid="edit-personal" @click="emit('edit', 'personal')"><Pencil class="size-4" aria-hidden="true" /> {{ t("common.edit") }}</UiButton>
      </template>
      <OrphanFactList :items="personal" />
    </UiSection>
  </div>
</template>
