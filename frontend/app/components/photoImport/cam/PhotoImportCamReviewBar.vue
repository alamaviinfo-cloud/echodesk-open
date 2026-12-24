<script setup lang="ts">
import { computed, nextTick, ref } from "vue";
import { CircleCheck, RotateCcw, Save, Trash2, XCircle } from "lucide-vue-next";
import type { PhotoImportDraftStatus } from "~/types/photoImport";
import type { ApproveBlock } from "~/utils/photoImport";
import type { ReviewBusy } from "~/composables/usePhotoImportReview";
import { useCamStickyBar } from "~/composables/useCamStickyBar";

/**
 * Glass review bar: stuck to the page foot, one primary "Approve and import"
 * that names how many "not sure" values are left while it is closed, and the approval's question asked in place
 * in the bar ("Approve and import" · "Cancel", Esc closes) instead of a window. The same rules as `PhotoImportReviewBar`:
 * closed with the reason until nothing is open; unsaved edits are saved first. Reject and delete ask their own confirm.
 */
const props = defineProps<{
  status: PhotoImportDraftStatus;
  dirty: boolean;
  block: ApproveBlock | null;
  pending: number;
  busy: ReviewBusy;
  /** What the approval will write (the same words as the window). */
  message: string;
}>();
const emit = defineEmits<{ save: []; approve: []; reject: []; remove: []; retry: [] }>();
const { t } = useI18n();
const stickyBar = useCamStickyBar();

const ready = computed(() => props.status === "ready");
const asking = ref(false);
const approveButton = ref<{ $el?: HTMLElement } | null>(null);
const question = ref<HTMLElement | null>(null);
const label = computed(() => (props.pending ? t("photoImport.cam.approveLeft", { n: props.pending }) : t(props.dirty ? "photoImport.cam.saveApprove" : "photoImport.cam.approve")));
const reason = computed(() => {
  if (!ready.value || !props.block || props.block === "busy") return "";
  return props.block === "unsure" ? t("photoImport.review.block.unsure", { n: props.pending }) : t(`photoImport.review.block.${props.block}`);
});

async function ask() {
  asking.value = true;
  await nextTick();
  question.value?.focus();
}
async function settle(yes: boolean) {
  asking.value = false;
  if (yes) emit("approve");
  else {
    await nextTick();
    approveButton.value?.$el?.focus?.();
  }
}
</script>

<template>
  <div :class="stickyBar" class="sticky bottom-0 z-10 space-y-v2-8 border-t border-v2-border py-v2-12" data-testid="photo-import-review-bar">
    <div v-if="asking" ref="question" tabindex="-1" class="cam-rise space-y-v2-8 focus:outline-none" role="group" :aria-label="t('photoImport.review.confirm.title')" data-testid="photo-import-cam-confirm" @keydown.esc.stop="settle(false)">
      <p class="text-v2-body-sm text-v2-text">{{ message }}</p>
      <div class="flex flex-wrap items-center gap-v2-8">
        <UiButton :loading="busy === 'approve'" :disabled="!!block" data-testid="photo-import-cam-confirm-yes" @click="settle(true)">
          <CircleCheck class="size-4" aria-hidden="true" /> {{ t("photoImport.cam.approve") }}
        </UiButton>
        <UiButton variant="ghost" data-testid="photo-import-cam-confirm-no" @click="settle(false)">{{ t("photoImport.cam.cancel") }}</UiButton>
      </div>
    </div>
    <div v-else class="flex flex-wrap items-center gap-v2-8">
      <template v-if="ready">
        <UiButton ref="approveButton" :disabled="!!block" :loading="busy === 'approve'" data-testid="photo-import-approve" @click="ask">
          <CircleCheck class="size-4" aria-hidden="true" /> {{ label }}
        </UiButton>
        <UiButton v-if="dirty" variant="outline" :loading="busy === 'save'" :disabled="!!busy" data-testid="photo-import-save" @click="emit('save')">
          <Save class="size-4" aria-hidden="true" /> {{ t("photoImport.review.save") }}
        </UiButton>
      </template>
      <UiButton v-if="status === 'failed'" :loading="busy === 'retry'" :disabled="!!busy" data-testid="photo-import-retry" @click="emit('retry')">
        <RotateCcw class="size-4" aria-hidden="true" /> {{ t("photoImport.review.retry") }}
      </UiButton>
      <UiButton v-if="ready || status === 'failed'" variant="outline" :loading="busy === 'reject'" :disabled="!!busy" data-testid="photo-import-reject" @click="emit('reject')">
        <XCircle class="size-4" aria-hidden="true" /> {{ t("photoImport.review.reject") }}
      </UiButton>
      <UiButton v-if="status !== 'approved'" variant="ghost" class="ms-auto" :loading="busy === 'delete'" :disabled="!!busy" data-testid="photo-import-delete" @click="emit('remove')">
        <Trash2 class="size-4" aria-hidden="true" /> {{ t("photoImport.review.delete") }}
      </UiButton>
    </div>
    <p v-if="reason && !asking" class="text-v2-body-sm text-v2-waiting" data-testid="photo-import-approve-reason" aria-live="polite">{{ reason }}</p>
  </div>
</template>
