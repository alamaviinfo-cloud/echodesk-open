<script setup lang="ts">
import type { VolunteerStatus } from "~/types";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import { familyOf } from "~/utils/status";
import { VOLUNTEER_FAMILY } from "~/utils/statusFamilies";

const props = defineProps<{ status: VolunteerStatus | string }>();

const { t, te } = useI18n();

const label = computed(() => {
  const key = `volunteers.status.${props.status}`;
  if (te(key)) return t(key);
  return props.status || "—";
});
</script>

<template>
  <UiStatusBadge
    :family="familyOf(VOLUNTEER_FAMILY, status)"
    :label="label"
  />
</template>
