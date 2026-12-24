<script setup lang="ts">
import { ref, watch } from "vue";
import { Eye } from "lucide-vue-next";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";

/**
 * The document number, masked even for identity readers (`••••12`). "Show" asks why (the server logs the reason
 * with the opening) and shows the number in this view only; it is forgotten when the version changes.
 */
const props = defineProps<{ assessmentId: string; masked: string }>();
const { t } = useI18n();
const toast = useToast();
const dialog = useConfirm();
const charity = useCharity();
const assessments = useAssessmentsApi();
const revealed = ref("");
const busy = ref(false);
watch(() => props.assessmentId, () => (revealed.value = ""));

async function reveal() {
  const reason = await dialog.prompt({
    title: t("assessments.detail.revealTitle"),
    message: t("assessments.detail.revealText"),
    inputLabel: t("assessments.detail.revealReason"),
    confirmText: t("assessments.detail.reveal"),
    required: true,
    maxLength: 500,
  });
  if (!reason || reason.trim().length < 3) return void (reason !== null && toast.error(t("errors.error.assessments.reason_required")));
  busy.value = true;
  try {
    revealed.value = (await assessments.revealDocument(props.assessmentId, reason.trim())).document_number;
  } catch (err) {
    toast.error(assessments.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <span class="inline-flex flex-wrap items-center gap-v2-8">
    <span class="font-mono tabular-nums" dir="ltr" data-testid="assessment-document">{{ revealed || masked }}</span>
    <UiButton v-if="masked && !revealed && charity.hasPermission('assessments.view_identity')" size="sm" variant="ghost" :loading="busy" data-testid="assessment-reveal" @click="reveal">
      <Eye class="size-4" aria-hidden="true" /> {{ t("assessments.detail.reveal") }}
    </UiButton>
  </span>
</template>
