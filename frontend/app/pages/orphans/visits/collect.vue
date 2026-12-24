<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { CheckCircle2, Footprints, Plus, TriangleAlert, WifiOff } from "lucide-vue-next";
import { useOrphanVisitCollect } from "~/composables/useOrphanVisitCollect";
import { useSentForm } from "~/composables/useSentForm";
import { useOnlineStatus } from "~/composables/useOnlineStatus";
import { useCollectFormOwner } from "~/composables/useCollectFormOwner";
import { todayIso } from "~/utils/date";
import {
  buildVisitItem, emptyVisitForm, fileLabel, queuedVisit, suggestedKind, visitFormFromItem, type QueuedVisit, type VisitFormState,
} from "~/utils/orphanVisits";
import type { VisitFileOption } from "~/types/orphanWorkflow";
import AssessmentQueuePanel from "~/components/assessments/AssessmentQueuePanel.vue";
import OrphanVisitForm from "~/components/orphans/OrphanVisitForm.vue";

// Phone visits of my orphan files, offline: every visit goes through the device queue the household assessments
// use (`utils/offlineQueue.ts`), each with its own `client_uuid`, so a visit filled without network is kept and sent
// later and a re-send never stores it twice. `?orphan=<id>` opens the form for that child: one of mine, or any open
// file an `orphans.edit` holder came from (kept in this tab only, `fileFor`). Came from a file:
// back, cancel and the saved screen lead to that file's Visits tab; a charity switch forgets it.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const route = useRoute();
const router = useRouter();
const dialog = useConfirm();
const charity = useCharity();
const { collector, ready, fileFor } = useOrphanVisitCollect();
const online = useOnlineStatus();
usePageTitle(computed(() => t("orphans.visits.collect.title")));

const view = ref<"list" | "form" | "done">("list");
const initial = ref<VisitFormState>(emptyVisitForm(todayIso()));
const replaces = ref<string | null>(null);
const formKey = ref(0);
const dirty = ref(false);
const submitting = ref(false);
const serverError = ref("");
const { waiting, follow } = useSentForm(() => view.value === "done" && (view.value = "list"));
useUnsavedGuard(() => view.value === "form" && dirty.value);

// Tenant (the glass design on or off): the list and queue shown are the open organization's only once
// its queue is ready; an open form is pinned to the organization and queue it was opened in (with that moment's files),
// stays filled across a switch, says so, and is sent only into that queue (`useCollectFormOwner`).
const owner = useCollectFormOwner(collector, () => view.value === "form");
const { listReady, elsewhere } = owner;
const opened = ref<VisitFileOption | null>(null);
const mine = computed(() => (listReady.value ? collector.value?.list.value ?? [] : []));
const withOpened = (list: VisitFileOption[], extra: VisitFileOption | null) => (extra && !list.some((f) => f.id === extra.id) ? [extra, ...list] : list);
const files = computed(() => withOpened(mine.value, opened.value));
const formOpened = ref<VisitFileOption | null>(null);
const formFiles = computed(() => withOpened(owner.formCollector.value?.list.value ?? [], formOpened.value));
// The queue keeps a file's number only (entries may sit on the device); the name is added on screen from the list this
// tab read from the server, never from the device.
const entries = computed(() => (listReady.value ? collector.value?.entries.value ?? [] : []).map((entry) => {
  const file = files.value.find((f) => f.id === entry.item.orphan_id);
  return file?.full_name ? { ...entry, household_label: fileLabel(file) } : entry;
}));
const status = computed(() => (listReady.value ? collector.value?.status.value ?? "loading" : "loading"));

const fromFile = ref<VisitFileOption | null>(null);
const savedFor = ref("");
const fileLink = (file: VisitFileOption) => `/orphans/${file.id}?tab=visits`;
const back = computed(() => (fromFile.value
  ? { to: fileLink(fromFile.value), label: t("orphans.visits.collect.backToFile", { number: fromFile.value.file_number }) }
  : { to: "/orphans/visits", label: t("orphans.visits.title") }));
const doneForFile = computed(() => !!fromFile.value && savedFor.value === fromFile.value.id);
const toFile = () => fromFile.value && void router.push(fileLink(fromFile.value));

function openForm(state: VisitFormState, replacing: string | null = null) {
  owner.pin();
  formOpened.value = opened.value;
  initial.value = state;
  replaces.value = replacing;
  serverError.value = "";
  dirty.value = false;
  formKey.value += 1;
  view.value = "form";
}

function startNew(orphanId = "") {
  const only = files.value.length === 1 ? files.value[0]! : null;
  const file = files.value.find((f) => f.id === orphanId) ?? only;
  openForm(emptyVisitForm(todayIso(), file?.id ?? "", suggestedKind(file?.status)));
}

async function load(afterSwitch = false) {
  [opened.value, fromFile.value] = [null, null];
  const charityAsked = charity.current.value?.id ?? "";
  const active = await ready(); // the open organization's queue only, never the previous one's
  const still = () => charityAsked === charity.current.value?.id;
  if (!active || !still()) return;
  owner.shown(charityAsked);
  await active.refresh();
  if (!still()) return;
  if (active.pending.value.length) void active.sync();
  // `?orphan=` names a file of the charity the page was opened in: never asked again in another one.
  const wanted = !afterSwitch && typeof route.query.orphan === "string" ? route.query.orphan : "";
  if (wanted && !mine.value.some((f) => f.id === wanted)) {
    const file = await fileFor(wanted);
    if (!still()) return;
    opened.value = file;
  }
  fromFile.value = (wanted && files.value.find((f) => f.id === wanted)) || null;
  if (wanted && view.value === "list" && fromFile.value) startNew(wanted);
}
onMounted(() => load());
watch(() => charity.current.value?.id, (id, before) => id && before && id !== before && void load(true));

function edit(entry: QueuedVisit) {
  openForm(visitFormFromItem(entry.item), entry.client_uuid);
  serverError.value = api.resolveError({ detail: entry.error });
}

async function cancel() {
  if (dirty.value) {
    const ok = await dialog.confirm({ message: t("orphans.visits.collect.discardConfirm"), danger: true, confirmText: t("orphans.visits.collect.discard") });
    if (!ok) return;
  }
  dirty.value = false;
  if (fromFile.value) return toFile();
  view.value = "list";
}

async function remove(entry: QueuedVisit) {
  const queue = collector.value;
  const ok = await dialog.confirm({ message: t("orphans.visits.collect.removeConfirm"), danger: true, confirmText: t("orphans.visits.collect.discard"), subject: files.value.find((f) => f.id === entry.item.orphan_id)?.file_number || undefined });
  // Only on the queue it was asked on: after a switch the open organization's queue is another one.
  if (ok && queue && queue === collector.value && listReady.value) await queue.remove(entry.client_uuid);
}

async function submit(state: VisitFormState) {
  if (elsewhere.value) return;
  const active = await ready();
  if (!active || !owner.owns(active)) return;
  submitting.value = true;
  serverError.value = "";
  const file = formFiles.value.find((f) => f.id === state.orphan_id);
  const entry = queuedVisit(buildVisitItem(state), { household_label: file?.file_number ?? "", round_name: t(`orphans.visits.kinds.${state.kind}`) });
  if (replaces.value && replaces.value !== entry.client_uuid) await active.remove(replaces.value);
  replaces.value = null;
  await active.enqueue(entry);
  await active.sync();
  if (active.entries.value.some((e) => e.client_uuid === entry.client_uuid && e.status === "queued") && !active.lastError.value) await active.sync();
  submitting.value = false;
  const after = active.entries.value.find((e) => e.client_uuid === entry.client_uuid);
  if (after?.status === "failed") {
    // Refused while the form is still open: fix it here; it stays in the queue as failed meanwhile.
    replaces.value = entry.client_uuid;
    serverError.value = api.resolveError({ detail: after.error });
    return;
  }
  follow(active, entry.client_uuid);
  savedFor.value = state.orphan_id;
  dirty.value = false;
  view.value = "done";
}
</script>

<template>
  <div class="mx-auto max-w-lg space-y-v2-16">
    <PageHeader :title="t('orphans.visits.collect.title')" :description="view === 'list' ? t('orphans.visits.collect.subtitle') : undefined" :icon="Footprints" :back-to="back.to" :back-label="back.label" />

    <p v-if="collector?.fromCache.value || !online" class="flex items-start gap-v2-8 rounded-v2-md border border-v2-border bg-v2-subtle px-v2-12 py-v2-8 text-v2-body-sm" role="status" data-testid="visit-offline">
      <WifiOff class="size-4 shrink-0" aria-hidden="true" /> {{ t("orphans.visits.collect.offline") }}
    </p>

    <template v-if="view === 'form'">
      <p v-if="elsewhere" class="flex items-start gap-v2-8 rounded-v2-md border border-v2-waiting-border bg-v2-waiting-surface px-v2-12 py-v2-8 text-v2-body-sm text-v2-waiting" role="status" data-testid="visit-elsewhere">
        <TriangleAlert class="size-4 shrink-0" aria-hidden="true" /> {{ t("orphans.visits.collect.elsewhere") }}
      </p>
      <OrphanVisitForm :key="formKey" :initial="initial" :files="formFiles" :submitting="submitting" :server-error="serverError" @submit="submit" @dirty="dirty = $event" />
      <UiButton variant="ghost" class="relative z-20 w-full" data-testid="visit-cancel" @click="cancel">{{ t("orphans.visits.collect.cancel") }}</UiButton>
    </template>

    <div v-else-if="view === 'done'" class="space-y-v2-16 rounded-v2-lg border border-v2-border bg-v2-surface p-v2-16 text-center" data-testid="visit-done">
      <CheckCircle2 class="mx-auto size-10 text-v2-done" aria-hidden="true" />
      <p class="font-semibold">{{ t(waiting ? "orphans.visits.collect.doneQueued" : "orphans.visits.collect.doneSent") }}</p>
      <UiButton v-if="doneForFile" class="h-12 w-full" data-testid="visit-to-file" @click="toFile">{{ t("orphans.visits.collect.toFile") }}</UiButton>
      <UiButton :variant="doneForFile ? 'outline' : 'default'" class="h-12 w-full" data-testid="visit-another" @click="startNew()">{{ t("orphans.visits.collect.another") }}</UiButton>
      <UiButton v-if="!doneForFile" variant="outline" class="h-12 w-full" @click="view = 'list'">{{ t("orphans.visits.collect.backToList") }}</UiButton>
    </div>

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
      <UiErrorState v-else-if="status === 'error'" compact :message="t('orphans.visits.collect.loadFailed')" @retry="load" />
      <EmptyState v-else-if="!files.length" bare :icon="Footprints" :title="t('orphans.visits.collect.noFiles')" :description="t('orphans.visits.collect.noFilesHint')" data-testid="visit-no-files" />
      <UiButton v-else class="h-12 w-full" data-testid="visit-start" @click="startNew()">
        <Plus class="size-5" aria-hidden="true" /> {{ t("orphans.visits.collect.start") }}
      </UiButton>
    </template>
  </div>
</template>
