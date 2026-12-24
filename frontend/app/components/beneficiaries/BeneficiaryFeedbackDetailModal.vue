<script setup lang="ts">
import { ShieldAlert } from "lucide-vue-next";
import type { BeneficiaryFeedbackItem, Membership } from "~/types";
import { FEEDBACK_STATUSES, feedbackContentHidden } from "~/composables/useBeneficiaryFeedback";

/** One feedback item: what was said, and (with edit permission) its status, assignee and resolution (`PATCH`). */
const props = defineProps<{ charityId: string; item: BeneficiaryFeedbackItem | null; recipient: string; canEdit: boolean }>();
const emit = defineEmits<{ close: []; saved: [] }>();

const { t } = useI18n();
const fmt = useFormat();
const api = useApi();
const toast = useToast();

const saving = ref(false);
const members = ref<Membership[] | null>(null);
const form = reactive({ status: "new", assigned_to_id: "", resolution: "" });
const statusOptions = computed(() => FEEDBACK_STATUSES.map((s) => ({ value: s, label: t(`beneficiaries.fs_${s}`) })));
const memberOptions = computed(() => (members.value ?? []).map((m) => ({ value: m.id, label: m.user_name })));

watch(() => props.item, async (item) => {
  if (!item) return;
  Object.assign(form, { status: item.status, assigned_to_id: item.assigned_to_id || "", resolution: item.resolution || "" });
  // The assignee list is today's members read, once per card.
  if (members.value === null) members.value = await api.get<Membership[]>(`/charities/${props.charityId}/members`).catch(() => []);
}, { immediate: true });

async function save() {
  if (!props.item || saving.value) return;
  saving.value = true;
  try {
    await api.patch(`/charities/${props.charityId}/feedback/${props.item.id}`, {
      status: form.status, assigned_to_id: form.assigned_to_id || null, resolution: form.resolution,
    });
    toast.success(t("beneficiaries.feedbackSaved"));
    emit("saved");
  } catch (e) {
    toast.error(api.resolveError(e));
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiModal :open="!!item" :title="t('beneficiaries.feedbackDetail')" @close="emit('close')">
    <div v-if="item" class="space-y-v2-12" data-testid="feedback-detail">
      <div class="flex flex-wrap items-center gap-v2-8">
        <span class="rounded-full border border-v2-border bg-v2-subtle px-v2-8 py-0.5 text-v2-caption text-v2-text">{{ t(`beneficiaries.fb_${item.type}`) }}</span>
        <span v-if="item.is_sensitive" class="inline-flex items-center gap-v2-4 text-v2-caption text-v2-problem">
          <ShieldAlert class="size-3.5" aria-hidden="true" /> {{ t("beneficiaries.sensitiveBadge") }}
        </span>
        <span class="text-v2-caption text-v2-muted">{{ t(`beneficiaries.ch_${item.channel}`) }} · {{ recipient }} · {{ fmt.dateTime(item.created_at) }}</span>
      </div>
      <p class="whitespace-pre-line rounded-v2-md bg-v2-subtle p-v2-12 text-v2-body">
        <UiHiddenValue v-if="feedbackContentHidden(item)" /><template v-else>{{ item.message || "—" }}</template>
      </p>
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('beneficiaries.fbStatus')"><UiSelect v-model="form.status" :options="statusOptions" :disabled="!canEdit" /></UiFormField>
        <UiFormField :label="t('beneficiaries.assignee')"><UiSelect v-model="form.assigned_to_id" :options="memberOptions" placeholder="—" :disabled="!canEdit" /></UiFormField>
      </div>
      <UiFormField :label="t('beneficiaries.resolution')"><UiTextarea v-model="form.resolution" :disabled="!canEdit" :rows="3" /></UiFormField>
    </div>
    <div class="mt-v2-24 flex justify-end gap-v2-8 border-t border-v2-border pt-v2-16">
      <UiButton variant="outline" @click="emit('close')">{{ t("common.close") }}</UiButton>
      <UiButton v-if="canEdit" :loading="saving" data-testid="feedback-detail-save" @click="save">{{ t("common.save") }}</UiButton>
    </div>
  </UiModal>
</template>
