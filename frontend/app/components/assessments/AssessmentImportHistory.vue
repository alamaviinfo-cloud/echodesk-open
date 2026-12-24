<script setup lang="ts">
import { onMounted, ref } from "vue";
import { Undo2 } from "lucide-vue-next";
import type { ImportRecord } from "~/types/assessments";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";
import { blockerKey } from "~/utils/assessments/importFields";
import type { StatusFamily } from "~/utils/status";

/**
 * Past imports (the last 100) with "Undo": deletes what the import created while nothing else depends on it;
 * otherwise the server names what depends on it (409 `rollback_blocked` + `blockers`) and nothing is deleted.
 */
const { t } = useI18n();
const fmt = useFormat();
const toast = useToast();
const dialog = useConfirm();
const assessments = useAssessmentsApi();
const items = ref<ImportRecord[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const blocked = ref<{ id: string; lines: string[] } | null>(null);
const busy = ref<string | null>(null);
const FAMILY: Record<ImportRecord["status"], StatusFamily> = { completed: "done", partial: "waiting", rolled_back: "closed" };

async function load() {
  try {
    items.value = await assessments.imports();
    state.value = "ready";
  } catch {
    state.value = "error";
  }
}
onMounted(load);
defineExpose({ reload: load });

function blockerLines(blockers: Record<string, number>): string[] {
  return Object.entries(blockers).map(([label, n]) => {
    const key = blockerKey(label);
    return `${key ? t(key) : label}: ${fmt.number(n)}`;
  });
}

async function rollback(item: ImportRecord) {
  const ok = await dialog.confirm({
    title: t("assessments.import.rollbackTitle"),
    message: t("assessments.import.rollbackConfirm", { households: item.households, people: item.people, assessments: item.assessments }),
    danger: true,
    confirmText: t("assessments.import.rollback"),
  });
  if (!ok) return;
  busy.value = item.id;
  blocked.value = null;
  try {
    await assessments.rollbackImport(item.id);
    toast.success(t("assessments.import.rolledBack"));
    await load();
  } catch (err) {
    const detail = (err as { detail?: unknown }).detail;
    if (detail && typeof detail === "object" && (detail as { code?: string }).code === "error.assessments.rollback_blocked") {
      blocked.value = { id: item.id, lines: blockerLines((detail as { blockers?: Record<string, number> }).blockers ?? {}) };
    } else toast.error(assessments.resolveError(err));
  } finally {
    busy.value = null;
  }
}
</script>

<template>
  <UiSection :title="t('assessments.import.history')" :level="3">
    <UiSkeletonList v-if="state === 'loading'" :rows="2" />
    <UiErrorState v-else-if="state === 'error'" compact @retry="load" />
    <p v-else-if="!items.length" class="text-sm text-v2-muted">{{ t("assessments.import.historyEmpty") }}</p>
    <ul v-else class="divide-y divide-border rounded-v2-md border border-v2-border" data-testid="import-history">
      <li v-for="item in items" :key="item.id" class="space-y-v2-4 px-v2-12 py-v2-8 text-sm">
        <div class="flex flex-wrap items-center gap-v2-8">
          <span class="min-w-0 flex-1 truncate font-medium">{{ item.file_name || "—" }}</span>
          <UiStatusBadge :family="FAMILY[item.status]" :label="t(`assessments.import.status.${item.status}`)" />
          <UiButton v-if="item.status !== 'rolled_back'" size="sm" variant="outline" :loading="busy === item.id" @click="rollback(item)">
            <Undo2 class="size-4" aria-hidden="true" /> {{ t("assessments.import.rollback") }}
          </UiButton>
        </div>
        <p class="tabular-nums text-v2-muted">
          {{ fmt.dateTime(item.created_at) }} · {{ item.round_code }} ·
          {{ t("assessments.import.historyCounts", { households: item.households, people: item.people, assessments: item.assessments }) }}
        </p>
        <div v-if="blocked?.id === item.id" class="rounded-v2-md border border-v2-problem-border bg-v2-problem-surface px-v2-12 py-v2-8" role="alert">
          <p class="font-medium text-v2-problem">{{ t("errors.error.assessments.rollback_blocked") }}</p>
          <ul class="list-disc ps-v2-16">
            <li v-for="line in blocked.lines" :key="line">{{ line }}</li>
          </ul>
        </div>
      </li>
    </ul>
  </UiSection>
</template>
