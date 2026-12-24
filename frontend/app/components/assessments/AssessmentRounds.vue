<script setup lang="ts">
import { computed, ref } from "vue";
import { Pencil, Plus, Trash2 } from "lucide-vue-next";
import type { AssessmentRound, RoundStatus } from "~/types/assessments";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";
import type { DataListColumn } from "~/utils/dataList";
import type { StatusFamily } from "~/utils/status";
import AssessmentRoundDialog from "~/components/assessments/AssessmentRoundDialog.vue";

/** The organization's rounds with their counts; managers create, edit and delete (an empty one). */
const props = defineProps<{ rounds: AssessmentRound[]; loading: boolean; error: string | null }>();
const emit = defineEmits<{ changed: []; retry: [] }>();
const { t } = useI18n();
const fmt = useFormat();
const toast = useToast();
const dialog = useConfirm();
const charity = useCharity();
const assessments = useAssessmentsApi();
const canManage = computed(() => charity.hasPermission("assessments.manage"));
const editing = ref<AssessmentRound | null>(null);
const open = ref(false);
const FAMILY: Record<RoundStatus, StatusFamily> = { planned: "draft", active: "active", closed: "closed" };

const dates = (r: AssessmentRound) => [r.starts_on, r.ends_on].map((d) => (d ? fmt.date(d, "short") : "…")).join(" – ");
const columns = computed<DataListColumn<AssessmentRound>[]>(() => [
  { key: "name", label: t("assessments.rounds.name"), role: "primary" },
  { key: "code_prefix", label: t("assessments.rounds.prefix"), role: "secondary", class: "font-mono" },
  { key: "dates", label: t("assessments.rounds.dates"), hideBelow: "lg", value: (r) => (r.starts_on || r.ends_on ? dates(r) : null) },
  { key: "households", label: t("assessments.rounds.households"), numeric: true, align: "end" },
  { key: "assessments", label: t("assessments.rounds.assessments"), numeric: true, align: "end" },
  { key: "status", label: t("assessments.rounds.status") },
  ...(canManage.value ? [{ key: "actions", label: t("assessments.rounds.actions"), align: "end" as const, value: () => null }] : []),
]);

function edit(round: AssessmentRound | null) {
  editing.value = round;
  open.value = true;
}

async function remove(round: AssessmentRound) {
  const ok = await dialog.confirm({ message: t("assessments.rounds.deleteConfirm", { name: round.name }), danger: true, confirmText: t("common.delete") });
  if (!ok) return;
  try {
    await assessments.deleteRound(round.id);
    toast.success(t("assessments.rounds.deleted"));
    emit("changed");
  } catch (err) {
    toast.error(assessments.resolveError(err));
  }
}

function saved() {
  open.value = false;
  emit("changed");
}
</script>

<template>
  <div class="space-y-v2-16">
    <div v-if="canManage" class="flex justify-end">
      <UiButton data-testid="round-new" @click="edit(null)"><Plus class="size-4" aria-hidden="true" /> {{ t("assessments.rounds.create") }}</UiButton>
    </div>
    <UiDataList
      :rows="props.rounds"
      :columns="columns"
      row-key="id"
      :label="t('assessments.tabs.rounds')"
      :loading="loading"
      :error="error"
      :empty-title="t('assessments.rounds.empty')"
      :empty-description="t('assessments.rounds.emptyHint')"
      @retry="emit('retry')"
    >
      <template #cell-status="{ row }">
        <UiStatusBadge :family="FAMILY[row.status]" :label="t(`assessments.choices.round_status.${row.status}`)" />
      </template>
      <template #cell-actions="{ row }">
        <span class="relative z-10 inline-flex gap-v2-4">
          <UiIconButton :label="t('assessments.rounds.edit')" @click="edit(row)"><Pencil class="size-4" /></UiIconButton>
          <UiIconButton v-if="!row.assessments" :label="t('common.delete')" @click="remove(row)"><Trash2 class="size-4" /></UiIconButton>
        </span>
      </template>
      <template #empty-actions>
        <UiButton v-if="canManage" size="sm" @click="edit(null)"><Plus class="size-4" aria-hidden="true" /> {{ t("assessments.rounds.create") }}</UiButton>
      </template>
    </UiDataList>
    <AssessmentRoundDialog v-if="canManage" :open="open" :round="editing" @close="open = false" @saved="saved" />
  </div>
</template>
