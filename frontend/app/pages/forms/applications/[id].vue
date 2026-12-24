<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import { Check, ClipboardList, GitMerge, Trash2, X } from "lucide-vue-next";
import type { ApplicationDetail } from "~/types/applications";
import ApplicationAnswers from "~/components/applications/ApplicationAnswers.vue";
import ApplicationMissingDocuments from "~/components/applications/ApplicationMissingDocuments.vue";
import ApplicationRowBadges from "~/components/applications/ApplicationRowBadges.vue";
import ApplicationRecordCard from "~/components/applications/ApplicationRecordCard.vue";
import ApplicationStatusBadge from "~/components/applications/ApplicationStatusBadge.vue";
import { useApplicationDecision } from "~/composables/useApplicationDecision";
import { usePageRefresh } from "~/composables/usePageRefresh";

// One application: answers, documents, the record it created or matched; accept / merge / reject. A volunteer
// application may wait for documents. The decisions are `useApplicationDecision` (the panel beside the list shares them).
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const route = useRoute();
const charity = useCharity();
const fmt = useFormat();

const id = String(route.params.id);
const base = computed(() => `/charities/${charity.current.value?.id}/applications/${id}`);
const app = ref<ApplicationDetail | null>(null);

/** File links are per viewer and expire: read the application again for fresh ones. */
async function refreshFiles() {
  return (await api.get<ApplicationDetail>(base.value)).files;
}
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const { busy, open, canEdit, canDelete, decide, remove: removeApplication } = useApplicationDecision(app, () => base.value, () => void load(true));
usePageTitle(computed(() => app.value?.applicant_name || app.value?.reference_code || t("applications.detail.title")));

// Tenant: an answer read for another charity than the one now open is thrown away.
let seq = 0;
async function load(quiet = false) {
  const ticket = ++seq;
  if (!quiet) state.value = "loading";
  try {
    const answer = await api.get<ApplicationDetail>(base.value);
    if (ticket !== seq) return;
    app.value = answer;
    state.value = "ready";
  } catch (err) {
    if (ticket !== seq) return;
    error.value = api.resolveError(err);
    state.value = "error";
  }
}
onMounted(() => load());
usePageRefresh(() => load(true));
// A charity switch drops the shown application in the same tick and reads the address again in the new charity.
watch(() => charity.current.value?.id, (now, before) => {
  if (!before || now === before) return;
  app.value = null;
  void load();
}, { flush: "sync" });

function documentsUpdated(detail: ApplicationDetail) {
  app.value = detail;
}

async function remove() {
  if (await removeApplication()) await navigateTo("/forms");
}
</script>

<template>
  <div>
    <PageHeader
      :title="app?.applicant_name || app?.reference_code || t('applications.detail.title')"
      :description="app ? `${app.form_title} · ${app.reference_code} · ${fmt.dateTime(app.created_at)}` : undefined"
      :icon="ClipboardList"
      back-to="/forms"
      :back-label="t('applications.title')"
    >
      <template v-if="app && (canEdit || canDelete)" #actions>
        <UiActionBar :primary="['accept', 'merge']">
          <UiButton v-if="canEdit && open" key="reject" variant="outline" :loading="busy === 'reject'" data-testid="review-reject" @click="decide('reject')"><X class="size-4" aria-hidden="true" /> {{ t("applications.review.reject") }}</UiButton>
          <UiButton v-if="canDelete" key="delete" variant="ghost" :loading="busy === 'delete'" data-testid="review-delete" @click="remove"><Trash2 class="size-4" aria-hidden="true" /> {{ t("common.delete") }}</UiButton>
          <UiButton v-if="canEdit && app.status === 'duplicate'" key="merge" :loading="busy === 'merge'" data-testid="review-merge" @click="decide('merge')"><GitMerge class="size-4" aria-hidden="true" /> {{ t("applications.review.merge") }}</UiButton>
          <UiButton v-if="canEdit && app.status === 'new'" key="accept" :loading="busy === 'accept'" data-testid="review-accept" @click="decide('accept')"><Check class="size-4" aria-hidden="true" /> {{ t("applications.review.accept") }}</UiButton>
        </UiActionBar>
      </template>
    </PageHeader>

    <UiSkeletonList v-if="state === 'loading'" :rows="6" />
    <UiErrorState v-else-if="state === 'error'" :message="error" @retry="load()" />
    <div v-else-if="app" class="grid gap-4 lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-start">
      <div class="min-w-0 space-y-4">
        <div class="flex flex-wrap items-center gap-2">
          <ApplicationStatusBadge :status="app.status" />
          <UiBadge variant="info">{{ t(`applications.kinds.${app.kind}`) }}</UiBadge>
          <ApplicationRowBadges :language="app.language" :documents-requested="app.documents_requested" />
        </div>
        <ApplicationAnswers :answers="app.answers" :files="app.files" :refresh-files="refreshFiles" />
      </div>
      <aside class="space-y-4">
        <ApplicationRecordCard :application="app" />
        <ApplicationMissingDocuments v-if="app.kind === 'volunteer'" :application="app" :url="`${base}/missing-documents`" :can-edit="canEdit" @updated="documentsUpdated" />
        <section v-if="app.reviewed_at" class="space-y-1 rounded-xl border border-border bg-card p-4 text-sm" data-testid="application-review">
          <h2 class="font-semibold">{{ t("applications.detail.reviewed") }}</h2>
          <p class="text-slate-600">{{ t("applications.detail.reviewedBy", { name: app.reviewed_by_name || "—", date: fmt.dateTime(app.reviewed_at) }) }}</p>
          <p v-if="app.review_note" class="whitespace-pre-line text-slate-800">{{ app.review_note }}</p>
        </section>
        <details class="rounded-xl border border-border bg-card p-4 text-sm">
          <summary class="cursor-pointer font-semibold">{{ t("applications.detail.consent", { date: fmt.dateTime(app.consent_at) }) }}</summary>
          <p class="mt-2 whitespace-pre-line text-slate-600">{{ app.consent_text }}</p>
        </details>
      </aside>
    </div>
  </div>
</template>
