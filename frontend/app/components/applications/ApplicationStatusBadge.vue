<script setup lang="ts">
import type { ApplicationStatus } from "~/types/applications";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import { familyOf } from "~/utils/status";
import { APPLICATION_FAMILY } from "~/utils/statusFamilies";

// New · Matched · Accepted · Rejected — text, not color alone.
defineProps<{ status: ApplicationStatus }>();
const { t } = useI18n();
</script>

<template>
  <UiStatusBadge
    :family="familyOf(APPLICATION_FAMILY, status)"
    :label="t(`applications.statuses.${status}`)"
    :data-testid="`application-status-${status}`"
  />
</template>
