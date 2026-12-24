<script setup lang="ts">
import { ref, watch } from "vue";
import { History, Undo2 } from "lucide-vue-next";
import type { ImportBatch } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";

// "Earlier imports": the organization's imports, newest first. A finished one can be undone (its files, the
// children and the households it opened) until one of its files was worked on: then the server answers 409
// `error.orphans.rollback_blocked`, shown in words. Tenant:
// a new charity drops the list in the same tick and a read or undo answered after a switch is thrown away.
const props = defineProps<{ charityId: string; version: number }>();

const { t } = useI18n();
const fmt = useFormat();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const orphans = useOrphans(() => props.charityId);
const batches = ref<ImportBatch[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const undoing = ref<string | null>(null);

let switches = 0;
let reads = 0;
watch(() => props.charityId, (id, before) => {
  if (!before || id === before) return;
  switches++;
  [batches.value, state.value, error.value, undoing.value] = [[], "loading", "", null];
}, { flush: "sync" });

async function load() {
  if (!props.charityId) return;
  const [at, read] = [switches, ++reads];
  if (!batches.value.length) state.value = "loading";
  try {
    const rows = await orphans.importBatches();
    if (at !== switches || read !== reads) return;
    batches.value = rows;
    state.value = "ready";
  } catch (err) {
    if (at !== switches || read !== reads) return;
    error.value = api.resolveError(err);
    state.value = "error";
  }
}
watch(() => [props.charityId, props.version], load, { immediate: true });

async function undo(batch: ImportBatch) {
  const ok = await dialog.confirm({
    title: t("orphans.import.batches.undoTitle"),
    message: batch.updated
      ? t("orphans.import.batches.undoUpdateMessage", { file: batch.file_name, n: batch.created, updated: batch.updated })
      : t("orphans.import.batches.undoMessage", { file: batch.file_name, n: batch.created }),
    confirmText: t("orphans.import.batches.undo"),
    subject: batch.file_name || t("orphans.import.batches.noName"),
    verb: t("orphans.import.batches.undo"),
    danger: true,
  });
  if (!ok) return;
  const at = switches;
  undoing.value = batch.id;
  try {
    const updated = await orphans.rollbackImport(batch.id);
    if (at !== switches) return;
    batches.value = batches.value.map((row) => (row.id === updated.id ? updated : row));
    toast.success(t("orphans.import.batches.undone"));
  } catch (err) {
    if (at === switches) toast.error(api.resolveError(err));
  } finally {
    if (at === switches) undoing.value = null;
  }
}
</script>

<template>
  <div data-testid="orphan-import-batches">
    <UiSkeletonList v-if="state === 'loading'" :rows="3" variant="cards" />
    <UiErrorState v-else-if="state === 'error'" compact :message="error" @retry="load" />
    <EmptyState v-else-if="!batches.length" bare :icon="History" :title="t('orphans.import.batches.empty')" />
    <ul v-else class="divide-y divide-v2-border rounded-v2-md border border-v2-border bg-v2-surface">
      <li
        v-for="batch in batches"
        :key="batch.id"
        class="flex flex-wrap items-start justify-between gap-v2-8 p-v2-12"
        :data-testid="`import-batch-${batch.id}`"
      >
        <div class="min-w-0 space-y-v2-4">
          <p class="flex flex-wrap items-center gap-v2-8">
            <span class="min-w-0 break-all font-v2-strong text-v2-strong">{{ batch.file_name || t("orphans.import.batches.noName") }}</span>
            <UiStatusBadge :family="batch.state === 'done' ? 'done' : 'closed'" :label="t(`orphans.import.batches.states.${batch.state}`)" />
          </p>
          <p class="text-v2-body-sm text-v2-text">
            {{ t("orphans.import.batches.counts", { created: batch.created, skipped: batch.skipped, failed: batch.failed, total: batch.total }) }}
            <template v-if="batch.updated || batch.unchanged">{{ " " + t("orphans.import.batches.updateCounts", { updated: batch.updated, unchanged: batch.unchanged }) }}</template>
          </p>
          <p v-if="batch.state === 'done' && !batch.rollbackable" class="text-v2-caption text-v2-muted" :data-testid="`import-not-rollbackable-${batch.id}`">
            {{ t("orphans.import.batches.notRollbackable") }}
          </p>
          <p class="text-v2-caption text-v2-muted">
            {{ t("orphans.import.batches.by", { name: batch.created_by?.name ?? t("orphans.import.batches.unknownPerson"), when: fmt.dateTime(batch.created_at) }) }}
          </p>
          <p v-if="batch.rolled_back_at" class="text-v2-caption text-v2-muted">
            {{ t("orphans.import.batches.rolledBackAt", { when: fmt.dateTime(batch.rolled_back_at) }) }}
          </p>
        </div>
        <UiButton
          v-if="batch.state === 'done' && batch.rollbackable"
          variant="outline"
          size="sm"
          :loading="undoing === batch.id"
          :disabled="!!undoing && undoing !== batch.id"
          :data-testid="`import-undo-${batch.id}`"
          @click="undo(batch)"
        >
          <Undo2 class="size-4" aria-hidden="true" /> {{ t("orphans.import.batches.undo") }}
        </UiButton>
      </li>
    </ul>
  </div>
</template>
