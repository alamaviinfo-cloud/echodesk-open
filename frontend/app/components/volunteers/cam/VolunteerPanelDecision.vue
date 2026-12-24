<script setup lang="ts">
import { computed, ref } from "vue";
import type { Volunteer, VolunteerStatus } from "~/types";

/**
 * The decision on a pending volunteer right in the panel: applied → take into review or reject; under review → approve or
 * reject (`POST …/transition`, the backend graph's steps). Rejecting is final, so it asks first. Only for those who may
 * change a volunteer's status; nothing for other statuses (the card has the rest).
 */
const props = defineProps<{ charityId: string; volunteer: Volunteer }>();
const emit = defineEmits<{ changed: [volunteer: Volunteer] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const charity = useCharity();

const NEXT: Partial<Record<VolunteerStatus, VolunteerStatus>> = { applied: "under_review", under_review: "approved" };
const forward = computed(() => NEXT[props.volunteer.status] ?? null);
const allowed = computed(() => charity.hasPermission("volunteers.change_status") || charity.hasPermission("volunteers.edit"));
const busy = ref<VolunteerStatus | null>(null);

async function move(to: VolunteerStatus) {
  if (busy.value) return;
  if (to === "rejected") {
    const sure = await dialog.confirm({
      title: t("volunteers.terminalConfirmTitle"),
      message: t("volunteers.terminalConfirmMessage", { status: t("volunteers.status.rejected") }),
      confirmText: t("volunteers.terminalConfirmAction"),
      danger: true,
      subject: props.volunteer.full_name,
    });
    if (!sure) return;
  }
  busy.value = to;
  try {
    const next = await api.post<Volunteer>(`/charities/${props.charityId}/volunteers/${props.volunteer.id}/transition`, { to_status: to, note: "" });
    toast.success(t("volunteers.cam.decision.done", { status: t(`volunteers.status.${next.status}`) }));
    emit("changed", next);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = null;
  }
}
</script>

<template>
  <div v-if="allowed && forward" class="flex flex-wrap gap-v2-8" data-testid="volunteer-panel-decision">
    <UiButton variant="outline" :loading="busy === 'rejected'" :disabled="!!busy" data-testid="volunteer-panel-reject" @click="move('rejected')">
      {{ t("volunteers.cam.decision.reject") }}
    </UiButton>
    <UiButton variant="outline" :loading="busy === forward" :disabled="!!busy" data-testid="volunteer-panel-forward" @click="move(forward)">
      {{ t(forward === "approved" ? "volunteers.cam.decision.approve" : "volunteers.cam.decision.review") }}
    </UiButton>
  </div>
</template>
