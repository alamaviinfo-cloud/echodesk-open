<script setup lang="ts">
import { computed, ref } from "vue";
import { Trash2 } from "lucide-vue-next";
import type { BeneficiaryHousehold } from "~/types";

// "Haneyi sil" in the household form, for `beneficiaries.delete` holders only. What blocks a delete (assessments,
// other records, a child's orphan file) is the server's call: it answers 409 with a code and the screen shows that
// code's text, never a guess of its own.
const props = defineProps<{ charityId: string; household: BeneficiaryHousehold; class?: string }>();
const emit = defineEmits<{ deleted: [household: BeneficiaryHousehold] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const charity = useCharity();

const canDelete = computed(() => charity.hasPermission("beneficiaries.delete"));
const deleting = ref(false);

async function remove() {
  const household = props.household;
  if (!(await dialog.confirm({ message: t("beneficiaries.deleteHouseholdConfirm"), danger: true, confirmText: t("common.delete") }))) return;
  deleting.value = true;
  try {
    await api.delete(`/charities/${props.charityId}/households/${household.id}`);
    emit("deleted", household);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    deleting.value = false;
  }
}
</script>

<template>
  <UiButton v-if="canDelete" variant="ghost" :class="props.class ? `text-danger ${props.class}` : 'text-danger'" :loading="deleting" data-testid="household-delete" @click="remove">
    <Trash2 class="size-4" aria-hidden="true" /> {{ t("beneficiaries.deleteHousehold") }}
  </UiButton>
</template>
