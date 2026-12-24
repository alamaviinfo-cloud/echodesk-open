<script setup lang="ts">
import { computed } from "vue";
import PanelFacts, { type PanelFact } from "~/components/PanelFacts.vue";
import type { OrphanDetail } from "~/types/orphans";
import { classWords, statusFamily } from "~/utils/orphans";
import { ageText } from "~/utils/date";

/**
 * What a child's panel shows: status, file number, age, groups, worker, next visit, open items and the open
 * decision's kind (no buttons: deciding stays on the file and the queue).
 */
const props = defineProps<{ orphan: OrphanDetail }>();

const { t } = useI18n();
const fmt = useFormat();

const facts = computed<PanelFact[]>(() => {
  const o = props.orphan;
  return [
    { key: "file_number", label: t("orphans.fields.file_number"), value: o.file_number, numeric: true },
    { key: "age", label: t("orphans.fields.age"), value: ageText(o.age, o.age_estimated) || "—", numeric: true },
    { key: "class", label: t("orphans.fields.orphan_class"), value: classWords(t, o.orphan_class, o.classes) },
    { key: "worker", label: t("orphans.fields.responsible_worker"), value: o.responsible_worker?.name || "—" },
    { key: "next_visit", label: t("orphans.cam.nextVisit"), value: o.next_visit_date ? fmt.date(o.next_visit_date) : "—", numeric: true },
    ...(o.on_waiting_list ? [{ key: "waiting", label: t("orphans.fields.waiting_days"), value: t("orphans.list.days", { n: o.waiting_days ?? 0 }, o.waiting_days ?? 0), numeric: true }] : []),
    { key: "open_items", label: t("orphans.list.openItems"), value: fmt.number(o.open_items ?? 0), numeric: true },
  ];
});
const pending = computed(() => props.orphan.pending_decision);
</script>

<template>
  <div class="space-y-v2-16">
    <div class="flex flex-wrap items-center gap-x-v2-12 gap-y-v2-4">
      <UiStatusBadge :family="statusFamily(orphan.status)" :label="t(`orphans.statuses.${orphan.status}`)" />
    </div>
    <PanelFacts :facts="facts" />
    <p v-if="pending" class="text-v2-body-sm text-v2-text" data-testid="orphan-cam-pending">
      {{ t("orphans.cam.pendingDecision", { kind: t(`orphans.decisions.kinds.${pending.kind}`) }) }}
    </p>
  </div>
</template>
