<script setup lang="ts">
import { computed } from "vue";
import { Check, GitMerge, X } from "lucide-vue-next";
import UiDrawer from "~/components/ui/Drawer.vue";
import UiButton from "~/components/ui/Button.vue";
import ApplicationPanelBody from "~/components/applications/cam/ApplicationPanelBody.vue";
import { useApplicationAccess } from "~/composables/useApplicationAccess";
import { useApplicationDecision, type ApplicationAction, type DecisionOutcome } from "~/composables/useApplicationDecision";
import { usePanelRecord } from "~/composables/usePanelRecord";
import type { RecordPanel } from "~/composables/useRecordPanel";
import type { ApplicationDetail } from "~/types/applications";
import { APPLICATION_KEY_PREFIX, applicationIdOf } from "~/utils/applicationPanel";

/**
 * The application open beside the list (`/forms?item=app-<id>`, up and down through the applications on screen, a
 * bottom sheet on phones). Every open reads `GET …/applications/{id}` fresh (answers, hidden values and per-viewer
 * file links are the server's; nothing from the list). Decided in place (reject, merge or accept) under the same
 * gates as the page, each question naming the applicant; a decision refreshes the inbox. Deleting stays on the page.
 */
const props = defineProps<{ panel: RecordPanel }>();
const emit = defineEmits<{ changed: [] }>();

const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const access = useApplicationAccess();

// The charity is read at call time from the same source as the panel's record key, never from a prop.
const urlOf = (key: string) => `/charities/${charity.current.value?.id}/applications/${applicationIdOf(key)}`;
const open = usePanelRecord<ApplicationDetail>(props.panel, {
  load: (key) => (applicationIdOf(key) ? api.get<ApplicationDetail>(urlOf(key)) : Promise.reject(new Error("not an application"))),
  resolveError: (err) => api.resolveError(err),
  enabled: () => access.viewKinds.value.length > 0,
});
const decision = useApplicationDecision(open.record, () => urlOf(props.panel.id.value), () => open.reload());
const app = computed(() => open.record.value);
const title = computed(() => app.value?.applicant_name || app.value?.reference_code || t("applications.detail.title"));

/** Fresh file links of the application on screen (not the address: it is empty while the panel slides out). */
async function refreshFiles() {
  const shown = app.value?.id;
  if (!shown || !props.panel.isOpen.value) return app.value?.files ?? [];
  return (await api.get<ApplicationDetail>(urlOf(`${APPLICATION_KEY_PREFIX}${shown}`))).files;
}

// The inbox is refreshed whenever the server's state may have moved: decided here, elsewhere (409/400), or here
// while the panel had already moved on.
const MOVED: DecisionOutcome[] = ["done", "conflict", "stale"];
async function decide(action: ApplicationAction) {
  if (MOVED.includes(await decision.decide(action))) emit("changed");
}
</script>

<template>
  <UiDrawer :open="panel.isOpen.value" :title="title" width-class="sm:w-[560px]" :panel="panel" @close="panel.close()">
    <div class="custom-scrollbar flex-1 overflow-y-auto overscroll-contain px-v2-24 py-v2-16" data-testid="application-panel">
      <UiSkeletonList v-if="open.state.value === 'loading'" variant="list" :rows="4" />
      <UiErrorState v-else-if="open.state.value === 'error'" compact :message="open.error.value" @retry="open.reload()" />
      <ApplicationPanelBody v-else-if="app" :application="app" :refresh-files="refreshFiles" />
    </div>
    <div v-if="app" class="cam-panel-foot flex flex-wrap justify-end gap-v2-8">
      <NuxtLink :to="`/forms/applications/${app.id}`" class="cam-btn cam-btn--ghost cam-btn--md inline-flex items-center gap-2 me-auto" data-testid="application-panel-open">
        {{ t("applications.cam.open") }}
      </NuxtLink>
      <template v-if="decision.canEdit.value && decision.open.value">
        <UiButton variant="outline" :loading="decision.busy.value === 'reject'" data-testid="application-panel-reject" @click="decide('reject')"><X class="size-4" aria-hidden="true" /> {{ t("applications.review.reject") }}</UiButton>
        <UiButton v-if="app.status === 'duplicate'" :loading="decision.busy.value === 'merge'" data-testid="application-panel-merge" @click="decide('merge')"><GitMerge class="size-4" aria-hidden="true" /> {{ t("applications.review.merge") }}</UiButton>
        <UiButton v-else :loading="decision.busy.value === 'accept'" data-testid="application-panel-accept" @click="decide('accept')"><Check class="size-4" aria-hidden="true" /> {{ t("applications.review.accept") }}</UiButton>
      </template>
    </div>
  </UiDrawer>
</template>
