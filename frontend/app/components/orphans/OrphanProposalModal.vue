<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { OrphanDecision, ProposalKind } from "~/types/orphanWorkflow";
import type { OrphanDetail } from "~/types/orphans";
import { useOrphanDecisions } from "~/composables/useOrphanDecisions";
import { choiceOptions } from "~/utils/orphans";
import { NOTE_MAX, PROPOSAL_TARGET, reasonCodesFor, reasonError } from "~/utils/orphanWorkflow";

// Preparing a decision: submitting (in verification → awaiting decision, a note is optional) or a proposal
// (suspend, reinstate, exit, readmit) with its reason. Someone else with `orphans.decide` approves it.
const props = defineProps<{ orphan: OrphanDetail; action: "submit" | ProposalKind | null }>();
const emit = defineEmits<{ done: [decision: OrphanDecision]; close: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const decisions = useOrphanDecisions();
const reason = ref("");
const note = ref("");
const tried = ref(false);
const busy = ref(false);

watch(() => props.action, () => {
  reason.value = "";
  note.value = "";
  tried.value = false;
});

const target = computed(() => (props.action && props.action !== "submit" ? PROPOSAL_TARGET[props.action] : ""));
const codes = computed(() => reasonCodesFor(target.value));
const problem = computed(() => (target.value ? reasonError(target.value, { reason: reason.value, note: note.value }) : ""));

async function save() {
  if (!props.action || busy.value) return;
  tried.value = true;
  if (problem.value) return;
  busy.value = true;
  try {
    const answer = props.action === "submit"
      ? await decisions.submit(props.orphan.id, note.value.trim())
      : await decisions.propose(props.orphan.id, { kind: props.action, reason: reason.value, note: note.value.trim() });
    toast.success(t(props.action === "submit" ? "orphans.workflow.submitted" : "orphans.workflow.proposed"));
    emit("done", answer);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <UiModal :open="!!action" size="sm" :title="action ? t(`orphans.workflow.actions.${action}`) : ''" @close="emit('close')">
    <form v-if="action" class="space-y-v2-12" data-testid="orphan-proposal-form" @submit.prevent="save">
      <p class="text-v2-body-sm text-v2-muted">{{ t("orphans.workflow.fourEyes") }}</p>
      <p v-if="target" class="text-v2-body-sm" data-testid="proposal-target">{{ t("orphans.workflow.target", { status: t(`orphans.statuses.${target}`) }) }}</p>
      <UiFormField v-if="codes.length" :label="t('orphans.workflow.reason')" :error="tried && problem === 'reasonRequired' ? t('orphans.workflow.errors.reasonRequired') : undefined" required>
        <UiSelect v-model="reason" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.reasons', codes)" data-testid="proposal-reason" />
      </UiFormField>
      <UiFormField
        :label="t('orphans.workflow.note')"
        :hint="target ? t('orphans.workflow.noteHint') : undefined"
        :error="tried && problem === 'noteRequired' ? t('orphans.workflow.errors.noteRequired') : undefined"
      >
        <UiTextarea v-model="note" :rows="3" :maxlength="NOTE_MAX" data-testid="proposal-note" />
      </UiFormField>
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton :loading="busy" data-testid="proposal-save" @click="save">{{ action ? t(`orphans.workflow.actions.${action}`) : "" }}</UiButton>
    </template>
  </UiModal>
</template>
