<script setup lang="ts">
import type { Membership } from "~/types";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import { familyOf } from "~/utils/status";
import { ADMIN_MEMBER_FAMILY } from "~/utils/statusFamilies";

defineProps<{ status: Membership["status"] }>();
const { t } = useI18n();
</script>

<template>
  <UiStatusBadge
    :family="familyOf(ADMIN_MEMBER_FAMILY, status)"
    :label="t(`common.${status}`)"
  />
</template>
