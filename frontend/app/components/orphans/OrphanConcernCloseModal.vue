<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { FollowUpInput, ProtectionConcern } from "~/types/orphanWorkflow";
import { useOrphanProtection } from "~/composables/useOrphanProtection";
import { todayIso } from "~/utils/date";
import { closeBody, closeErrors, emptyCloseDraft, TEXT_MAX } from "~/utils/orphanProtection";

// Closing a protection record or adding a follow-up. Closing needs "reported to the ministry: yes / no" and why,
// either way, and the day it was reported when yes.
const props = defineProps<{ concern: ProtectionConcern | null; mode: "close" | "followUp" | null }>();
const emit = defineEmits<{ saved: [concern: ProtectionConcern]; close: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const protection = useOrphanProtection();
const today = todayIso();
const draft = ref(emptyCloseDraft());
const follow = ref<FollowUpInput>({ happened_on: today, note: "", next_follow_up_on: null });
const tried = ref(false);
const busy = ref(false);

watch(() => [props.concern?.id, props.mode], () => {
  draft.value = emptyCloseDraft();
  follow.value = { happened_on: today, note: "", next_follow_up_on: null };
  tried.value = false;
});

const errors = computed(() => (props.mode === "close" ? closeErrors(draft.value, today) : {}));
const followError = computed(() => (props.mode === "followUp" && (!follow.value.happened_on || follow.value.happened_on > today) ? t("orphans.protection.errors.dateInFuture") : undefined));

async function save() {
  const c = props.concern;
  if (!c || busy.value) return;
  tried.value = true;
  if (Object.keys(errors.value).length || followError.value) return;
  busy.value = true;
  try {
    const answer = props.mode === "close"
      ? await protection.close(c.id, closeBody(draft.value))
      : await protection.followUp(c.id, { ...follow.value, note: follow.value.note.trim(), next_follow_up_on: follow.value.next_follow_up_on || null });
    toast.success(t(props.mode === "close" ? "orphans.protection.closed" : "orphans.protection.followUpSaved"));
    emit("saved", answer);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
const err = (key: "reported" | "reason" | "reported_on") => (tried.value && errors.value[key] ? t(errors.value[key]!) : undefined);
</script>

<template>
  <UiModal :open="!!concern && !!mode" size="md" :title="mode === 'close' ? t('orphans.protection.actions.close') : t('orphans.protection.actions.followUp')" @close="emit('close')">
    <form v-if="mode === 'close'" class="space-y-v2-12" data-testid="concern-close-form" @submit.prevent="save">
      <p class="text-v2-body-sm text-v2-muted">{{ t("orphans.protection.closeHint") }}</p>
      <UiFormField :label="t('orphans.protection.fields.reported')" :error="err('reported')" required>
        <div class="flex gap-v2-16" role="radiogroup">
          <label v-for="value in (['yes', 'no'] as const)" :key="value" class="flex min-h-10 items-center gap-v2-8">
            <input v-model="draft.reported" type="radio" name="concern-reported" :value="value" class="size-4" :data-testid="`concern-reported-${value}`" /> {{ t(`orphans.visits.${value}`) }}
          </label>
        </div>
      </UiFormField>
      <UiFormField :label="t('orphans.protection.fields.reason')" :error="err('reason')" required>
        <UiTextarea v-model="draft.reason" :rows="2" maxlength="1000" data-testid="concern-reason" />
      </UiFormField>
      <UiFormField v-if="draft.reported === 'yes'" :label="t('orphans.protection.fields.reportedOn')" :error="err('reported_on')" required>
        <UiInput v-model="draft.reported_on" type="date" :max="today" data-testid="concern-reported-on" />
      </UiFormField>
      <UiFormField :label="t('orphans.protection.fields.closingNote')">
        <UiTextarea v-model="draft.closing_note" :rows="2" maxlength="1000" />
      </UiFormField>
    </form>
    <form v-else-if="mode === 'followUp'" class="space-y-v2-12" data-testid="concern-follow-form" @submit.prevent="save">
      <UiFormField :label="t('orphans.protection.fields.happenedOn')" :error="tried ? followError : undefined" required>
        <UiInput v-model="follow.happened_on" type="date" :max="today" />
      </UiFormField>
      <UiFormField :label="t('orphans.protection.fields.followNote')">
        <UiTextarea v-model="follow.note" :rows="3" :maxlength="TEXT_MAX" data-testid="concern-follow-note" />
      </UiFormField>
      <UiFormField :label="t('orphans.protection.fields.nextFollowUp')">
        <UiInput :model-value="follow.next_follow_up_on ?? ''" type="date" @update:model-value="follow.next_follow_up_on = $event || null" />
      </UiFormField>
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton :loading="busy" data-testid="concern-modal-save" @click="save">{{ t("common.save") }}</UiButton>
    </template>
  </UiModal>
</template>
