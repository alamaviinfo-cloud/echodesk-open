<script setup lang="ts">
import { computed, ref } from "vue";
import { Lock } from "lucide-vue-next";
import type { OrphanDecision } from "~/types/orphanWorkflow";
import { useOrphanDecisions } from "~/composables/useOrphanDecisions";
import { decisionButtons } from "~/utils/orphanWorkflow";
import type { DecideMode } from "~/composables/useOrphanDecideForm";
import OrphanDecideInline from "~/components/orphans/cam/OrphanDecideInline.vue";

// The buttons of one pending decision. Four eyes, in plain words: the person who prepared it sees the decide buttons
// disabled with the reason ("You prepared this decision; someone else must decide") and may take it back.
// The decider's form opens in place on the card (`OrphanDecideInline`).
const props = defineProps<{ decision: OrphanDecision }>();
const emit = defineEmits<{ changed: [decision: OrphanDecision] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const charity = useCharity();
const decisions = useOrphanDecisions();
const mode = ref<DecideMode | null>(null);
const cancelling = ref(false);

const buttons = computed(() => decisionButtons(props.decision, { decide: charity.hasPermission("orphans.decide") }));
const blockedId = computed(() => `decision-${props.decision.id}-own`);

function done(answer: OrphanDecision) {
  mode.value = null;
  emit("changed", answer);
}

// Taking it back acts only in the charity it was asked in: a switch while the confirm is open ends it (the confirm
// lives outside the card, which the switch unmounts). The confirm names the file (`subject`).
async function cancel() {
  const askedIn = charity.current.value?.id;
  const asked = await dialog.confirm({ message: t("orphans.decisions.cancelConfirm"), confirmText: t("orphans.decisions.cancel"), subject: props.decision.file_number });
  if (!asked || charity.current.value?.id !== askedIn) return;
  cancelling.value = true;
  try {
    const answer = await decisions.cancel(props.decision.id);
    toast.success(t("orphans.decisions.cancelled"));
    emit("changed", answer);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    cancelling.value = false;
  }
}
</script>

<template>
  <div v-if="buttons.show || buttons.cancel" class="space-y-v2-8" data-testid="decision-actions">
    <div class="flex flex-wrap gap-v2-8">
      <template v-if="buttons.show">
        <UiButton size="sm" :disabled="!buttons.enabled" :aria-describedby="buttons.preparerBlocked ? blockedId : undefined" data-testid="decision-approve" @click="mode = 'approve'">
          {{ t(decision.kind === "accept_or_reject" ? "orphans.decisions.decide" : "orphans.decisions.approve") }}
        </UiButton>
        <UiButton size="sm" variant="outline" :disabled="!buttons.enabled" data-testid="decision-send-back" @click="mode = 'sendBack'">{{ t("orphans.decisions.sendBack") }}</UiButton>
        <UiButton v-if="buttons.decline" size="sm" variant="outline" :disabled="!buttons.enabled" data-testid="decision-decline" @click="mode = 'decline'">{{ t("orphans.decisions.decline") }}</UiButton>
      </template>
      <UiButton v-if="buttons.cancel" size="sm" variant="ghost" :loading="cancelling" data-testid="decision-cancel" @click="cancel">{{ t("orphans.decisions.cancel") }}</UiButton>
    </div>
    <p v-if="buttons.preparerBlocked" :id="blockedId" class="flex items-start gap-v2-8 text-v2-body-sm text-v2-waiting" data-testid="decision-own">
      <Lock class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("orphans.decisions.yourOwn") }}
    </p>
    <OrphanDecideInline v-if="mode" :decision="decision" :mode="mode" @done="done" @close="mode = null" />
  </div>
</template>
