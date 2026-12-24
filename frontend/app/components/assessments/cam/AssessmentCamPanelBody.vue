<script setup lang="ts">
import { computed } from "vue";
import PanelFacts, { type PanelFact } from "~/components/PanelFacts.vue";
import type { AssessmentDetail } from "~/types/assessments";
import { SECTIONS, sectionHidden } from "~/utils/assessments/choices";
import { householdLabel } from "~/utils/assessments/form";

/**
 * The summary of one assessment version in the panel: its state rings, the facts of the visit, the possible
 * duplicates (codes only) and the sections this role may not read as the locked "Gizli" pill, never as empty.
 */
const props = defineProps<{ detail: AssessmentDetail }>();
const { t } = useI18n();
const fmt = useFormat();

const facts = computed<PanelFact[]>(() => {
  const d = props.detail;
  const members = d.total_members ?? (d.members.length || null);
  return [
    { key: "household", label: t("assessments.list.household"), value: householdLabel(d.household) || "—" },
    { key: "round", label: t("assessments.list.round"), value: d.round.name || "—" },
    { key: "visit_date", label: t("assessments.list.visitDate"), value: d.visit_date ? fmt.date(d.visit_date) : "—" },
    { key: "place", label: t("assessments.list.place"), value: d.region || d.city || "—" },
    { key: "members", label: t("assessments.list.members"), value: members === null ? "—" : fmt.number(members), numeric: true },
    { key: "source", label: t("assessments.cam.source"), value: t(`assessments.choices.source.${d.source}`) },
  ];
});
const locked = computed(() => SECTIONS.filter((section) => sectionHidden(section, props.detail.hidden)));
</script>

<template>
  <div class="space-y-v2-24">
    <div class="flex flex-wrap items-center gap-x-v2-12 gap-y-v2-4 text-v2-body-sm text-v2-muted">
      <UiStatusBadge v-if="detail.is_latest" family="active" :label="t('assessments.detail.latest')" />
      <UiStatusBadge v-else family="closed" :label="t('assessments.detail.older')" />
      <UiStatusBadge v-if="!detail.consent_given" family="waiting" :label="t('assessments.list.consentMissing')" />
      <UiStatusBadge v-if="detail.review_count" family="problem" :label="t('assessments.list.reviewCount', { n: detail.review_count }, detail.review_count)" />
      <span>{{ t("assessments.detail.savedAt", { at: fmt.dateTime(detail.created_at) }) }}</span>
    </div>
    <PanelFacts :facts="facts" />

    <p v-if="detail.possible_duplicates?.length" class="flex flex-wrap items-center gap-v2-8 text-v2-body-sm" data-testid="assessment-cam-duplicates">
      <UiStatusBadge family="problem" :label="t('assessments.list.possibleDuplicate')" />
      <bdi v-for="other in detail.possible_duplicates" :key="other.id" class="font-mono" dir="ltr">{{ other.code }}</bdi>
    </p>

    <section v-if="locked.length" data-testid="assessment-cam-locked">
      <h3 class="mb-v2-8 text-v2-body-sm font-v2-strong text-v2-text">{{ t("assessments.cam.lockedSections") }}</h3>
      <ul class="divide-y divide-v2-border">
        <li v-for="section in locked" :key="section.key" class="flex items-center justify-between gap-v2-12 py-v2-8 text-v2-body-sm" :data-locked="section.key">
          <span class="min-w-0 truncate">{{ t(`assessments.sections.${section.key}.title`) }}</span>
          <UiHiddenValue :label="t(`assessments.detail.hidden.${section.level}`)" />
        </li>
      </ul>
    </section>
  </div>
</template>
