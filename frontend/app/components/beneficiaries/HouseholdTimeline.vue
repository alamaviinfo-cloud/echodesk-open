<script setup lang="ts">
import { computed, watch } from "vue";
import { Home, PencilLine } from "lucide-vue-next";
import type { BeneficiaryHousehold } from "~/types";
import type { ChangeEntry } from "~/types/history";
import RecordTimeline, { type TimelineEvent, type TimelineFilter } from "~/components/record/RecordTimeline.vue";
import { useChangeHistory } from "~/composables/useChangeHistory";
import { canViewRecordHistory } from "~/utils/history";
import { fieldLabel } from "~/utils/fieldLabel";

/**
 * A household's History tab: when it was made and which fields changed, newest first. The entries come
 * from the change history only for people who may read it (`canViewRecordHistory`) and name the fields, never their
 * values (a hidden value never shows here); the full history with undo opens from the button.
 */
const props = defineProps<{ household: BeneficiaryHousehold }>();
const emit = defineEmits<{ changed: [] }>();

const ROOT = "beneficiaries.BeneficiaryHousehold";
const { t, te } = useI18n();
const charity = useCharity();
const canSeeChanges = computed(() => canViewRecordHistory(ROOT, (code) => charity.hasPermission(code)));
const history = useChangeHistory(() => (canSeeChanges.value ? { root_model: ROOT, root_id: props.household.id } : null));

// An in-place edit changes `updated_at`: the changes are read again quietly.
watch(() => [props.household.id, props.household.updated_at, canSeeChanges.value] as const, ([, , can], before) => {
  if (!can) return;
  void history.load(!!before);
}, { immediate: true });

const IGNORED = new Set(["updated_at"]);

function changeEvent(entry: ChangeEntry): TimelineEvent | null {
  // Only the household's own row: its members have their own pages.
  if (entry.model !== ROOT || entry.object_id !== props.household.id) return null;
  const by = entry.actor?.name || t("ui.record.timeline.system");
  if (entry.action === "create") return { id: entry.id, at: entry.created_at, kind: "change", title: t("ui.record.timeline.created"), by, icon: Home };
  if (entry.action !== "update") return null;
  const fields = [...entry.changes.map((change) => change.field), ...entry.hidden_fields].filter((field) => !IGNORED.has(field));
  if (!fields.length) return null;
  const names = [...new Set(fields.map((field) => fieldLabel(field, t, te)))].join(", ");
  return { id: entry.id, at: entry.created_at, kind: "change", title: t("ui.record.timeline.changed", { fields: names }), by, icon: PencilLine };
}

const events = computed<TimelineEvent[]>(() => (canSeeChanges.value
  ? history.entries.value.map(changeEvent).filter((event): event is TimelineEvent => !!event)
  : []));
const filters: TimelineFilter[] = [];
</script>

<template>
  <UiSection :title="t('ui.record.timeline.tab')" flush data-testid="household-timeline">
    <template #action>
      <HistoryButton :root-model="ROOT" :root-id="household.id" :title="household.head_name" :label="t('ui.record.timeline.allHistory')" @reverted="emit('changed')" />
    </template>
    <p v-if="!canSeeChanges" class="text-v2-body-sm text-v2-muted">{{ t("beneficiaries.householdRecord.noHistoryAccess") }}</p>
    <RecordTimeline v-else :events="events" :filters="filters" :loading="history.state.value === 'loading'" />
  </UiSection>
</template>
