<script setup lang="ts">
import { computed, watch } from "vue";
import { PencilLine, Shuffle, UserPlus } from "lucide-vue-next";
import type { Volunteer, VolunteerStatusLogEntry } from "~/types";
import type { ChangeEntry } from "~/types/history";
import RecordTimeline, { type TimelineEvent, type TimelineFilter } from "~/components/record/RecordTimeline.vue";
import { useChangeHistory } from "~/composables/useChangeHistory";
import { canViewRecordHistory } from "~/utils/history";
import { fieldLabel } from "~/utils/fieldLabel";

/**
 * A volunteer's history tab as one timeline: status changes and field changes, newest first.
 * Field changes come from the change history only for people who may read it (`canViewRecordHistory`) and name the
 * fields, never their values (sensitive values are never stored); the full history with undo opens from the button.
 */
const props = defineProps<{ volunteer: Volunteer; statusLog: VolunteerStatusLogEntry[] }>();
const emit = defineEmits<{ changed: [] }>();

const ROOT = "volunteers.Volunteer";
const { t, te } = useI18n();
const charity = useCharity();
const canSeeChanges = computed(() => canViewRecordHistory(ROOT, (code) => charity.hasPermission(code)));
const history = useChangeHistory(() => (canSeeChanges.value ? { root_model: ROOT, root_id: props.volunteer.id } : null));

// An in-place edit changes `updated_at`: the field changes are read again quietly.
watch(() => [props.volunteer.id, props.volunteer.updated_at, canSeeChanges.value] as const, ([, , can], before) => {
  if (!can) return;
  void history.load(!!before);
}, { immediate: true });

const status = (value: string) => (te(`volunteers.status.${value}`) ? t(`volunteers.status.${value}`) : value);
// Status has its own lines; the rest move on their own.
const IGNORED = new Set(["status", "updated_at", "last_activity_at"]);

function changeEvent(entry: ChangeEntry): TimelineEvent | null {
  // Only the volunteer's own row: skills and documents have their own tabs.
  if (entry.model !== ROOT || entry.object_id !== props.volunteer.id) return null;
  const by = entry.actor?.name || t("ui.record.timeline.system");
  if (entry.action === "create") return { id: entry.id, at: entry.created_at, kind: "change", title: t("ui.record.timeline.created"), by, icon: UserPlus };
  if (entry.action !== "update") return null;
  const fields = [...entry.changes.map((change) => change.field), ...entry.hidden_fields].filter((field) => !IGNORED.has(field));
  if (!fields.length) return null;
  const names = [...new Set(fields.map((field) => fieldLabel(field, t, te)))].join(", ");
  return { id: entry.id, at: entry.created_at, kind: "change", title: t("ui.record.timeline.changed", { fields: names }), by, icon: PencilLine };
}

const events = computed<TimelineEvent[]>(() => [
  ...props.statusLog.map((entry) => ({
    id: `s-${entry.id}`,
    at: entry.changed_at,
    kind: "status",
    title: entry.from_status
      ? t("ui.record.timeline.statusChange", { from: status(entry.from_status), to: status(entry.to_status) })
      : t("ui.record.timeline.statusFirst", { to: status(entry.to_status) }),
    detail: entry.note || undefined,
    by: entry.automatic ? t("volunteers.automaticChange") : entry.changed_by_name || undefined,
    icon: Shuffle,
  })),
  ...(canSeeChanges.value ? history.entries.value.map(changeEvent).filter((event): event is TimelineEvent => !!event) : []),
]);

const filters = computed<TimelineFilter[]>(() => (canSeeChanges.value
  ? [
      { key: "status", label: t("ui.record.timeline.kindStatus"), kinds: ["status"] },
      { key: "change", label: t("ui.record.timeline.kindChange"), kinds: ["change"] },
    ]
  : []));
</script>

<template>
  <UiSection :title="t('ui.record.timeline.tab')" flush data-testid="volunteer-timeline">
    <template #action>
      <HistoryButton :root-model="ROOT" :root-id="volunteer.id" :title="volunteer.full_name" :label="t('ui.record.timeline.allHistory')" @reverted="emit('changed')" />
    </template>
    <RecordTimeline :events="events" :filters="filters" :loading="canSeeChanges && history.state.value === 'loading'" />
  </UiSection>
</template>
