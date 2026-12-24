<script setup lang="ts">
import type { BeneficiaryStatus } from "~/types";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import { familyOf } from "~/utils/status";
import { BENEFICIARY_FAMILY } from "~/utils/statusFamilies";

const props = defineProps<{ status: BeneficiaryStatus | string }>();

const { t, te } = useI18n();

const label = computed(() => {
  const key = `beneficiaries.st_${props.status}`;
  if (te(key)) return t(key);
  return props.status || "—";
});
</script>

<template>
  <UiStatusBadge
    :family="familyOf(BENEFICIARY_FAMILY, status)"
    :label="label"
  />
</template>
