<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { ClipboardPen, Plus } from "lucide-vue-next";
import { useAssessmentCollect } from "~/composables/useAssessmentCollect";
import { useSentForm } from "~/composables/useSentForm";
import { useOnlineStatus } from "~/composables/useOnlineStatus";
import { buildPayload, emptyForm, formFromPayload, householdLabel, type AssessmentFormState } from "~/utils/assessments/form";
import { queuedAssessment, type QueuedAssessment } from "~/utils/assessments/queue";
import { useCollectFormOwner } from "~/composables/useCollectFormOwner";
import AssessmentCollectForm from "~/components/assessments/AssessmentCollectForm.vue";
import AssessmentQueuePanel from "~/components/assessments/AssessmentQueuePanel.vue";
import AssessmentCollectDone from "~/components/assessments/AssessmentCollectDone.vue";
import AssessmentCollectNotice from "~/components/assessments/AssessmentCollectNotice.vue";

// Field collection of household assessments on a phone, offline: every submission goes through the device queue
// (`client_uuid` per submission, `POST /assessments/sync`), so a visit filled without network is kept and sent later.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const dialog = useConfirm();
const charity = useCharity();
const { collector, ready } = useAssessmentCollect();
const online = useOnlineStatus();
usePageTitle(computed(() => t("assessments.collect.title")));

const view = ref<"list" | "form" | "done">("list");
const initial = ref<AssessmentFormState>(emptyForm());
const replaces = ref<string | null>(null);
const formKey = ref(0);
const dirty = ref(false);
const submitting = ref(false);
const serverError = ref("");
const { waiting, follow } = useSentForm(() => view.value === "done" && (view.value = "list"));
useUnsavedGuard(() => view.value === "form" && dirty.value);

const [rounds, entries] = [computed(() => collector.value?.rounds.value ?? []), computed(() => collector.value?.entries.value ?? [])];
const owner = useCollectFormOwner(collector, () => view.value === "form"); // tenant rules
const { listReady, elsewhere, formRounds } = owner;
const status = computed(() => (listReady.value ? collector.value?.status.value ?? "loading" : "loading"));

async function load() {
  const charityAsked = charity.current.value?.id ?? "";
  const active = await ready(); // the open organization's queue only, never the previous one's
  if (!active || charityAsked !== charity.current.value?.id) return;
  owner.shown(charityAsked);
  await active.refresh();
  if (active.pending.value.length) void active.sync();
}
onMounted(load);
watch(() => charity.current.value?.id, (id, before) => id && before && id !== before && void load());

function openForm(state: AssessmentFormState, replacing: string | null = null) {
  owner.pin();
  [initial.value, replaces.value, serverError.value, dirty.value] = [state, replacing, "", false];
  formKey.value += 1;
  view.value = "form";
}

function startNew() {
  const state = emptyForm();
  if (rounds.value.length === 1) state.round_id = rounds.value[0]!.id;
  openForm(state);
}

function edit(entry: QueuedAssessment) {
  openForm(formFromPayload(entry.item, entry.household_label), entry.client_uuid);
  serverError.value = api.resolveError({ detail: entry.error });
}

/** "Cancel": a filled form is not thrown away without asking. */
async function cancel() {
  if (dirty.value) {
    const ok = await dialog.confirm({ message: t("assessments.collect.discardConfirm"), danger: true, confirmText: t("assessments.collect.discard") });
    if (!ok) return;
  }
  dirty.value = false;
  view.value = "list";
}

async function remove(entry: QueuedAssessment) {
  const [queue, subject] = [collector.value, entry.household_label || t("assessments.collect.newHousehold")];
  const ok = await dialog.confirm({ message: t("assessments.collect.removeConfirm"), danger: true, confirmText: t("assessments.collect.remove"), subject });
  if (ok && queue && queue === collector.value && listReady.value) await queue.remove(entry.client_uuid);
}

async function submit(state: AssessmentFormState) {
  if (elsewhere.value) return;
  const active = await ready();
  if (!active || !owner.owns(active)) return;
  submitting.value = true;
  serverError.value = "";
  const round = rounds.value.find((r) => r.id === state.round_id);
  const label = state.household.mode === "existing" ? state.household.label : householdLabel({ code: "", head_name: state.household.new.head_name.trim() });
  const entry = queuedAssessment(buildPayload(state), { round_name: round ? `${round.code_prefix} · ${round.name}` : "", household_label: label });
  if (replaces.value) await active.remove(replaces.value);
  replaces.value = null;
  await active.enqueue(entry);
  await active.sync();
  // A run already going when this entry was queued did not take it: one more, unless the network just failed.
  if (active.entries.value.some((e) => e.client_uuid === entry.client_uuid && e.status === "queued") && !active.lastError.value) await active.sync();
  submitting.value = false;
  const after = active.entries.value.find((e) => e.client_uuid === entry.client_uuid);
  if (after?.status === "failed") {
    // Refused while the form is still open: fix it here (the next send replaces it with a new key). It stays in the
    // queue as failed meanwhile, so leaving the form never loses it.
    replaces.value = entry.client_uuid;
    serverError.value = api.resolveError({ detail: after.error });
    return;
  }
  follow(active, entry.client_uuid);
  dirty.value = false;
  view.value = "done";
}
</script>

<template>
  <div class="mx-auto max-w-lg space-y-v2-16">
    <PageHeader :title="t('assessments.collect.title')" :description="view === 'list' ? t('assessments.collect.subtitle') : undefined" :icon="ClipboardPen" back-to="/assessments" />

    <AssessmentCollectNotice v-if="collector?.fromCache.value || !online" kind="offline" />

    <template v-if="view === 'form'">
      <AssessmentCollectNotice v-if="elsewhere" kind="elsewhere" />
      <AssessmentCollectForm :key="formKey" :initial="initial" :rounds="formRounds" :online="online" :submitting="submitting" :server-error="serverError" @submit="submit" @dirty="dirty = $event" />
      <UiButton variant="ghost" class="relative z-20 w-full" data-testid="assessment-cancel" @click="cancel">{{ t("assessments.collect.cancel") }}</UiButton>
    </template>

    <AssessmentCollectDone v-else-if="view === 'done'" :queued="waiting" @another="startNew" @back="view = 'list'" />

    <template v-else>
      <AssessmentQueuePanel
        v-if="collector && entries.length && listReady"
        :entries="entries"
        :persistent="collector.persistent.value"
        :syncing="collector.syncing.value"
        :online="online"
        :last-error="collector.lastError.value"
        @send="collector.sync(true)"
        @edit="edit"
        @remove="remove"
      />
      <UiSkeletonList v-if="status === 'loading' || status === 'idle'" :rows="2" />
      <UiErrorState v-else-if="status === 'error'" compact :message="t('assessments.collect.loadFailed')" @retry="load" />
      <EmptyState v-else-if="!rounds.length" bare :icon="ClipboardPen" :title="t('assessments.collect.noRounds')" :description="t('assessments.collect.noRoundsHint')" />
      <UiButton v-else class="h-12 w-full text-base" data-testid="assessment-start" @click="startNew">
        <Plus class="size-5" aria-hidden="true" /> {{ t("assessments.collect.start") }}
      </UiButton>
    </template>
  </div>
</template>
