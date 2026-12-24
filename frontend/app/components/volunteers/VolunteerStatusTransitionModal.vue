<script setup lang="ts">
import { AlertOctagon } from "lucide-vue-next";
import type { Volunteer, VolunteerStatus } from "~/types";

export interface VolunteerTransitionPayload {
  to_status: VolunteerStatus;
  note: string;
}

const props = defineProps<{
  open: boolean;
  volunteer: Volunteer | null;
  /** Applies the transition. The button stays busy until it settles, success or not. */
  submit: (payload: VolunteerTransitionPayload) => Promise<unknown>;
}>();

const emit = defineEmits<{ close: [] }>();

const { t } = useI18n();
const dialog = useConfirm();
const charity = useCharity();

// Mirrors the backend TRANSITION_GRAPH in api/volunteers/services.py.
const TRANSITION_GRAPH: Record<VolunteerStatus, VolunteerStatus[]> = {
  applied: ["under_review", "rejected", "leaved"],
  under_review: ["approved", "active", "inactive", "rejected", "leaved"],
  approved: ["active", "inactive", "leaved"],
  active: ["inactive", "risk", "leaved"],
  inactive: ["active", "risk", "leaved"],
  risk: ["active", "inactive", "leaved"],
  rejected: [],
  leaved: ["active", "inactive"],
};

// A rejected application can never be reopened (no outgoing transitions).
const TERMINAL: VolunteerStatus[] = ["rejected"];

const availableStatuses = computed<VolunteerStatus[]>(() => {
  if (!props.volunteer) return [];
  const from = props.volunteer.status;
  const next = TRANSITION_GRAPH[from] ?? [];
  // Someone who may not see the risk status gets "inactive" for it, so the server refuses a move between the two.
  if (charity.hasPermission("volunteers.view_risk")) return next;
  return next.filter((status) => status !== "risk" && !(from === "risk" && status === "inactive"));
});

const statusOptions = computed(() =>
  availableStatuses.value.map((s) => ({
    value: s,
    label: TERMINAL.includes(s)
      ? t("volunteers.statusFinal", { status: t(`volunteers.status.${s}`) })
      : t(`volunteers.status.${s}`),
  })),
);

const toStatus = ref<VolunteerStatus | "">("");
const note = ref("");
const saving = ref(false);

const isTerminal = computed(() => !!toStatus.value && TERMINAL.includes(toStatus.value));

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

async function onSubmit() {
  if (!toStatus.value || saving.value) return;
  const target = toStatus.value;
  if (isTerminal.value) {
    const confirmed = await dialog.confirm({
      title: t("volunteers.terminalConfirmTitle"),
      message: t("volunteers.terminalConfirmMessage", { status: t(`volunteers.status.${target}`) }),
      confirmText: t("volunteers.terminalConfirmAction"),
      danger: true,
    });
    if (!confirmed) return;
  }
  saving.value = true;
  try {
    await props.submit({ to_status: target, note: note.value.trim() });
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" :title="t('volunteers.transitionTitle')" @close="emit('close')">
    <form class="space-y-4" @submit.prevent="onSubmit">
      <p class="text-sm text-muted-foreground">{{ t("volunteers.transitionHint") }}</p>

      <p v-if="availableStatuses.length === 0" class="rounded-md bg-slate-50 px-3 py-2 text-sm">
        {{ t("volunteers.noFurtherTransitions") }}
      </p>

      <UiFormField v-else :label="t('volunteers.newStatus')" required>
        <UiSelect v-model="toStatus" :options="statusOptions" placeholder="—" data-testid="transition-status" />
      </UiFormField>

      <div
        v-if="isTerminal"
        class="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-800"
        role="alert"
        data-testid="terminal-warning"
      >
        <AlertOctagon class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        <span>{{ t("volunteers.terminalWarning") }}</span>
      </div>

      <UiFormField
        :label="isTerminal ? t('volunteers.rejectionReason') : t('volunteers.transitionNote')"
        :hint="t('volunteers.transitionNoteHint')"
      >
        <UiTextarea v-model="note" :rows="3" />
      </UiFormField>

      <div class="flex justify-end gap-2 pt-2">
        <UiButton variant="outline" type="button" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
        <UiButton
          :variant="isTerminal ? 'destructive' : 'default'"
          :disabled="!toStatus"
          :loading="saving"
          type="submit"
          data-testid="transition-submit"
        >
          {{ t("volunteers.applyTransition") }}
        </UiButton>
      </div>
    </form>
  </UiModal>
</template>
