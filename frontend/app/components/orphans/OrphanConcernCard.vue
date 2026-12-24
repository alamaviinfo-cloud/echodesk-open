<script setup lang="ts">
import { computed, ref } from "vue";
import type { ProtectionConcern, ProtectionFollowUp } from "~/types/orphanWorkflow";
import { useOrphanProtection } from "~/composables/useOrphanProtection";
import { canOpenDraft, concernFamily, riskFamily } from "~/utils/orphanProtection";

// One protection record for an officer: type, risk, what was seen and done, the next follow-up, the ministry answer
// once closed; "Details" opens its follow-ups (each opening is written to the protection access log). In the glass design
// panel the follow-ups come with the panel's own read (`followUps`), so there is no second read and no toggle.
const props = defineProps<{ concern: ProtectionConcern; followUps?: ProtectionFollowUp[] }>();
const emit = defineEmits<{ edit: []; followUp: []; close: []; changed: [concern: ProtectionConcern] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const fmt = useFormat();
const protection = useOrphanProtection();
const read = ref<ProtectionFollowUp[] | null>(null);
const followUps = computed(() => props.followUps ?? read.value);
const busy = ref(false);

async function toggleDetails() {
  if (read.value) return void (read.value = null);
  try {
    read.value = (await protection.get(props.concern.id)).follow_ups ?? [];
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

async function act(action: "open" | "reopen") {
  busy.value = true;
  try {
    const answer = action === "open" ? await protection.update(props.concern.id, { open: true }) : await protection.reopen(props.concern.id);
    toast.success(t(action === "open" ? "orphans.protection.opened" : "orphans.protection.reopened"));
    emit("changed", answer);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <article class="space-y-v2-8 rounded-v2-lg border border-v2-border bg-v2-surface p-v2-16" :data-concern="concern.id" data-testid="concern-card">
    <div class="flex flex-wrap items-center gap-v2-8">
      <p class="min-w-0 flex-1 font-semibold">{{ concern.concern_type ? t(`orphans.protection.types.${concern.concern_type}`) : t("orphans.protection.statuses.draft") }}</p>
      <UiStatusBadge v-if="concern.risk_level" :family="riskFamily(concern.risk_level)" :label="t(`orphans.protection.risks.${concern.risk_level}`)" />
      <UiStatusBadge :family="concernFamily(concern.status)" :label="t(`orphans.protection.statuses.${concern.status}`)" />
    </div>
    <p class="text-v2-body-sm text-v2-muted">
      {{ t("orphans.protection.household", { code: concern.household.code }) }} ·
      <template v-if="concern.orphan"><span class="font-mono">{{ concern.orphan.file_number }}</span><template v-if="concern.orphan.full_name"> · {{ concern.orphan.full_name }}</template></template>
      <template v-else>{{ t("orphans.protection.noFile") }}</template>
      · {{ t(`orphans.protection.sources.${concern.source}`) }}
    </p>
    <p v-if="concern.observed" class="whitespace-pre-line text-v2-body-sm"><span class="text-v2-muted">{{ t("orphans.protection.fields.observed") }}:</span> {{ concern.observed }}</p>
    <p v-if="concern.actions_taken" class="whitespace-pre-line text-v2-body-sm"><span class="text-v2-muted">{{ t("orphans.protection.fields.actions") }}:</span> {{ concern.actions_taken }}</p>
    <p v-if="concern.status === 'draft'" class="text-v2-body-sm text-v2-waiting">{{ t("orphans.protection.draftHint") }}</p>
    <p v-if="concern.next_follow_up_on && concern.status !== 'closed'" class="text-v2-body-sm">{{ t("orphans.protection.nextFollowUpOn", { date: fmt.date(concern.next_follow_up_on) }) }}</p>
    <p v-if="concern.status === 'closed'" class="text-v2-body-sm" data-testid="concern-ministry">
      {{ concern.reported_to_ministry ? t("orphans.protection.reportedYes", { date: concern.reported_on ? fmt.date(concern.reported_on) : "" }) : t("orphans.protection.reportedNo") }}
      · {{ concern.ministry_report_reason }}
    </p>
    <div v-if="followUps" class="space-y-v2-4 rounded-v2-md bg-v2-subtle p-v2-12" data-testid="concern-follow-ups">
      <p class="text-v2-body-sm font-medium">{{ t("orphans.protection.followUps") }}</p>
      <p v-if="!followUps.length" class="text-v2-body-sm text-v2-muted">{{ t("orphans.protection.noFollowUps") }}</p>
      <p v-for="row in followUps" :key="row.id" class="whitespace-pre-line text-v2-body-sm"><span class="text-v2-muted">{{ fmt.date(row.happened_on) }}<template v-if="row.created_by"> · {{ row.created_by.name }}</template>:</span> {{ row.note }}</p>
    </div>
    <div class="flex flex-wrap gap-v2-8">
      <UiButton v-if="!props.followUps" size="sm" variant="ghost" data-testid="concern-details" @click="toggleDetails">{{ t(followUps ? "orphans.protection.actions.hideDetails" : "orphans.protection.actions.details") }}</UiButton>
      <UiButton v-if="canOpenDraft(concern)" size="sm" :loading="busy" data-testid="concern-open" @click="act('open')">{{ t("orphans.protection.actions.open") }}</UiButton>
      <template v-if="concern.status !== 'closed'">
        <UiButton size="sm" variant="outline" data-testid="concern-edit" @click="emit('edit')">{{ t("orphans.protection.actions.edit") }}</UiButton>
        <UiButton v-if="concern.status === 'open'" size="sm" variant="outline" data-testid="concern-follow" @click="emit('followUp')">{{ t("orphans.protection.actions.followUp") }}</UiButton>
        <UiButton v-if="concern.status === 'open'" size="sm" variant="outline" data-testid="concern-close" @click="emit('close')">{{ t("orphans.protection.actions.close") }}</UiButton>
      </template>
      <UiButton v-else size="sm" variant="outline" :loading="busy" data-testid="concern-reopen" @click="act('reopen')">{{ t("orphans.protection.actions.reopen") }}</UiButton>
    </div>
  </article>
</template>
