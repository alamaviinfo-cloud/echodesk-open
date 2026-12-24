<script setup lang="ts">
import { computed } from "vue";
import PanelFacts, { type PanelFact } from "~/components/PanelFacts.vue";
import ApplicationAnswers from "~/components/applications/ApplicationAnswers.vue";
import ApplicationRecordCard from "~/components/applications/ApplicationRecordCard.vue";
import ApplicationRowBadges from "~/components/applications/ApplicationRowBadges.vue";
import ApplicationStatusBadge from "~/components/applications/ApplicationStatusBadge.vue";
import type { ApplicationDetail, ApplicationFile } from "~/types/applications";

/**
 * What the application panel shows: the state ring and kind, form ·
 * reference · received, the decision when there is one, the record it made or matched, then the answers (hidden
 * values stay hidden, file links are read again when they expire) and the consent text folded.
 */
const props = defineProps<{ application: ApplicationDetail; refreshFiles: () => Promise<ApplicationFile[]> }>();

const { t } = useI18n();
const fmt = useFormat();

const facts = computed<PanelFact[]>(() => {
  const a = props.application;
  const list: PanelFact[] = [
    { key: "form", label: t("applications.cam.form"), value: a.form_title || "—" },
    { key: "reference", label: t("applications.cam.reference"), value: a.reference_code },
    { key: "received", label: t("people.applications.received"), value: fmt.dateTime(a.created_at) },
  ];
  if (a.reviewed_at) list.push({ key: "reviewed", label: t("applications.detail.reviewed"), value: t("applications.detail.reviewedBy", { name: a.reviewed_by_name || "—", date: fmt.dateTime(a.reviewed_at) }) });
  return list;
});
</script>

<template>
  <div class="space-y-v2-24" data-testid="application-panel-body">
    <div class="flex flex-wrap items-center gap-x-v2-12 gap-y-v2-4 text-v2-body-sm text-v2-muted">
      <ApplicationStatusBadge :status="application.status" />
      <span>{{ t(`applications.kinds.${application.kind}`) }}</span>
      <ApplicationRowBadges :language="application.language" :documents-requested="application.documents_requested" />
    </div>
    <PanelFacts :facts="facts" />
    <p v-if="application.review_note" class="whitespace-pre-line text-v2-body-sm text-v2-text" data-testid="application-panel-note">{{ application.review_note }}</p>
    <ApplicationRecordCard :application="application" />
    <ApplicationAnswers :answers="application.answers" :files="application.files" :refresh-files="refreshFiles" />
    <details class="text-v2-body-sm">
      <summary class="cursor-pointer font-v2-strong text-v2-text">{{ t("applications.detail.consent", { date: fmt.dateTime(application.consent_at) }) }}</summary>
      <p class="mt-v2-8 whitespace-pre-line text-v2-muted">{{ application.consent_text }}</p>
    </details>
  </div>
</template>
