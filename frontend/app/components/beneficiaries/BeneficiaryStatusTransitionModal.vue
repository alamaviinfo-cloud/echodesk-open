<script setup lang="ts">
import { ArchiveRestore } from "lucide-vue-next";
import type { Beneficiary, BeneficiaryStatus } from "~/types";

export interface BeneficiaryTransitionPayload {
  to_status: BeneficiaryStatus;
  note: string;
}

const props = defineProps<{
  open: boolean;
  beneficiary: Beneficiary | null;
  /** Applies the transition. The button stays busy until it settles, success or not. */
  submit: (payload: BeneficiaryTransitionPayload) => Promise<unknown>;
}>();

const emit = defineEmits<{ close: [] }>();

const { t } = useI18n();

const ACTIVE_STATUSES: BeneficiaryStatus[] = ["registered", "verified", "served", "inactive"];

// Moves between the active statuses, and archived -> any active status (restore). Archiving has one way in: the
// record page's "⋯" › Archive, which asks for the reason.
const availableStatuses = computed<BeneficiaryStatus[]>(() => {
  const current = props.beneficiary?.status;
  if (!current) return [];
  return ACTIVE_STATUSES.filter((s) => s !== current);
});

const statusOptions = computed(() =>
  availableStatuses.value.map((s) => ({ value: s, label: t(`beneficiaries.st_${s}`) })),
);

const isArchived = computed(() => props.beneficiary?.status === "archived");

const toStatus = ref<BeneficiaryStatus | "">("");
const note = ref("");
const saving = ref(false);

const canSubmit = computed(() => !!toStatus.value);

watch(
  () => props.open,
  (open) => {
    if (open) {
      toStatus.value = "";
      note.value = "";
      saving.value = false;
    }
  },
);

function quickPick(status: BeneficiaryStatus) {
  toStatus.value = status;
}

async function onSubmit() {
  if (!toStatus.value || !canSubmit.value || saving.value) return;
  saving.value = true;
  try {
    await props.submit({ to_status: toStatus.value, note: note.value.trim() });
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" :title="t('beneficiaries.changeStatus')" @close="emit('close')">
    <form class="space-y-4" @submit.prevent="onSubmit">
      <p class="text-sm text-muted-foreground">{{ t("beneficiaries.transitionHint") }}</p>

      <!-- Quick restore affordance -->
      <button
        v-if="isArchived"
        type="button"
        class="flex w-full items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 transition-colors hover:border-emerald-300 hover:bg-emerald-50"
        :class="{ 'border-emerald-400 bg-emerald-50 text-emerald-700': toStatus === 'registered' }"
        :aria-pressed="toStatus === 'registered'"
        @click="quickPick('registered')"
      >
        <ArchiveRestore class="size-4" /> {{ t("beneficiaries.restore") }}
      </button>

      <UiFormField :label="t('beneficiaries.newStatus')" required>
        <UiSelect v-model="toStatus" :options="statusOptions" placeholder="—" data-testid="transition-status" />
      </UiFormField>

      <UiFormField :label="t('beneficiaries.statusNote')" :hint="t('beneficiaries.statusNoteHint')">
        <UiTextarea v-model="note" :rows="3" />
      </UiFormField>

      <div class="flex justify-end gap-2 pt-2">
        <UiButton variant="outline" type="button" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
        <UiButton :disabled="!canSubmit" :loading="saving" type="submit" data-testid="transition-submit">
          {{ t("beneficiaries.applyStatus") }}
        </UiButton>
      </div>
    </form>
  </UiModal>
</template>
