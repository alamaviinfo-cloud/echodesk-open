<script setup lang="ts">
import { useId } from "vue";
import type { OrphanDecideForm } from "~/composables/useOrphanDecideForm";
import { choiceOptions } from "~/utils/orphans";
import { NOTE_MAX } from "~/utils/orphanWorkflow";

// The decider's fields (hint, accept / reject, coded reason, note, joining the waiting list), for the window and
// the form in place on the decision card. State and checks live in `useOrphanDecideForm`.
const props = defineProps<{ form: OrphanDecideForm; mode: "approve" | "sendBack" | "decline" }>();

const { t } = useI18n();
const waitingHintId = useId();
const { target, reason, note, joinWaitingList, tried, choosing, codes, problem, hint } = props.form;
</script>

<template>
  <p class="text-v2-body-sm text-v2-muted">{{ hint }}</p>
  <fieldset v-if="choosing" class="m-0 space-y-v2-8 border-0 p-0">
    <legend class="mb-v2-4 text-v2-body-sm font-medium">{{ t("orphans.decisions.choice") }}</legend>
    <label v-for="value in (['active', 'not_eligible'] as const)" :key="value" class="flex min-h-10 items-center gap-v2-8">
      <input v-model="target" type="radio" name="decide-target" :value="value" :aria-label="t(value === 'active' ? 'orphans.decisions.accept' : 'orphans.decisions.reject')" class="size-4" :data-testid="`decide-${value}`" @change="reason = ''" />
      {{ t(value === "active" ? "orphans.decisions.accept" : "orphans.decisions.reject") }}
    </label>
  </fieldset>
  <UiFormField v-if="codes.length" :label="t('orphans.workflow.reason')" :error="tried && problem === 'reasonRequired' ? t('orphans.workflow.errors.reasonRequired') : undefined" required>
    <UiSelect v-model="reason" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.reasons', codes)" data-testid="decide-reason" />
  </UiFormField>
  <UiFormField
    :label="mode === 'approve' ? t('orphans.decisions.decisionNote') : t('orphans.workflow.note')"
    :hint="t('orphans.workflow.noteHint')"
    :error="tried && problem === 'noteRequired' ? t('orphans.workflow.errors.noteRequired') : undefined"
  >
    <UiTextarea v-model="note" :rows="3" :maxlength="NOTE_MAX" data-testid="decide-note" />
  </UiFormField>
  <label v-if="choosing && target === 'active'" class="flex min-h-10 items-start gap-v2-8 text-v2-body-sm">
    <input v-model="joinWaitingList" type="checkbox" class="mt-0.5 size-4" :aria-label="t('orphans.decisions.joinWaitingList')" :aria-describedby="waitingHintId" data-testid="decide-waiting-list" />
    <span>{{ t("orphans.decisions.joinWaitingList") }} <span :id="waitingHintId" class="block text-v2-muted">{{ t("orphans.decisions.joinWaitingListHint") }}</span></span>
  </label>
</template>
