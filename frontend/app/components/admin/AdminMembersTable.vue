<script setup lang="ts">
import { computed } from "vue";
import type { Membership } from "~/types";
import UiDataList from "~/components/ui/DataList.vue";
import type { DataListColumn } from "~/utils/dataList";
import { roleDisplayName } from "~/utils/permissions";
import { teamColorClasses } from "~/utils/teamColors";

// Flat list of members (a table from `md`, cards on phones); row actions come from the page through the slot.
defineProps<{ members: Membership[] }>();
defineSlots<{ actions(props: { member: Membership }): unknown }>();

const { t } = useI18n();
const fmt = useFormat();

const columns = computed<DataListColumn<Membership>[]>(() => [
  { key: "user_name", label: t("common.name"), role: "primary" },
  { key: "roles", label: t("members.role") },
  { key: "teams", label: t("teams.title"), hideBelow: "lg" },
  { key: "status", label: t("common.status") },
  { key: "joined_at", label: t("members.joinedAt"), value: (m) => fmt.date(m.joined_at) },
]);
</script>

<template>
  <UiDataList :rows="members" :columns="columns" row-key="id" :label="t('members.title')" :empty-title="t('members.noMembers')">
    <template #cell-user_name="{ row }">
      <span class="inline-flex flex-wrap items-center gap-v2-8">
        {{ row.user_name }}
        <UiBadge v-if="row.is_owner" variant="primary">{{ t("members.owner") }}</UiBadge>
      </span>
      <span class="block text-v2-caption font-v2-regular text-v2-muted">{{ row.user_email }}</span>
    </template>
    <template #cell-roles="{ row }">
      <span class="flex flex-wrap gap-v2-4">
        <UiBadge v-for="role in row.roles" :key="role">{{ roleDisplayName(role, t) }}</UiBadge>
        <span v-if="!row.roles.length" class="text-v2-muted">—</span>
      </span>
    </template>
    <template #cell-teams="{ row }">
      <span class="flex flex-wrap gap-v2-4">
        <span
          v-for="team in row.teams"
          :key="team.id"
          class="inline-flex items-center gap-v2-4 rounded-v2-sm px-v2-8 text-v2-caption font-v2-strong"
          :class="teamColorClasses(team.color).badge"
          :title="team.role || undefined"
        >
          {{ team.name }}
          <span v-if="team.is_lead" class="sr-only">({{ t("teams.lead") }})</span>
          <span v-if="team.is_lead" aria-hidden="true">★</span>
        </span>
        <span v-if="!row.teams.length" class="text-v2-muted">—</span>
      </span>
    </template>
    <template #cell-status="{ row }"><AdminMemberStatusBadge :status="row.status" /></template>
    <template #actions="{ row }"><slot name="actions" :member="row" /></template>
  </UiDataList>
</template>
