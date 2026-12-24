<script setup lang="ts">
import { Plus, Sparkles, Star } from "lucide-vue-next";
import type { Membership } from "~/types";
import type { TeamGroup, TeamGroupMember } from "~/utils/memberGroups";
import { roleDisplayName } from "~/utils/permissions";
import { teamColorClasses } from "~/utils/teamColors";

// One team (or the "no team" bucket) with its staff and matching volunteers.
const props = defineProps<{ group: TeamGroup; canAddToTeam: boolean }>();
const emit = defineEmits<{ addToTeam: [teamId: string] }>();
defineSlots<{ actions(props: { member: Membership }): unknown }>();

const { t } = useI18n();
const colors = computed(() => teamColorClasses(props.group.team?.color));
const initial = (name: string) => (name.trim().charAt(0) || "?").toLocaleUpperCase();

/** The team role label; one that only repeats the Lead badge ("Lead") is dropped. */
function teamRole(entry: TeamGroupMember): string {
  const role = entry.role.trim();
  if (!entry.is_lead) return role;
  const leadWords = ["lead", t("teams.lead").toLocaleLowerCase()];
  return leadWords.includes(role.toLocaleLowerCase()) ? "" : role;
}

/** The Owner badge next to the name already says it; don't repeat the Owner role on the right. */
function shownRoles(membership: Membership): string[] {
  return membership.is_owner ? membership.roles.filter((role) => role !== "Owner") : membership.roles;
}
</script>

<template>
  <UiCard class="overflow-hidden" data-testid="member-team-group">
    <div class="flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3 sm:px-5" :class="group.team ? colors.header : 'bg-slate-50'">
      <span class="size-2.5 shrink-0 rounded-full" :class="group.team ? colors.dot : 'bg-slate-400'" aria-hidden="true" />
      <div class="min-w-0 flex-1">
        <div class="flex items-center gap-2">
          <h2 class="text-sm font-semibold">{{ group.team ? group.team.name : t("members.noTeamGroup") }}</h2>
          <UiBadge v-if="group.team?.is_system">{{ t("teams.system") }}</UiBadge>
        </div>
        <p v-if="group.team?.description" class="truncate text-xs text-slate-600">{{ group.team.description }}</p>
      </div>
      <span class="text-xs font-medium text-slate-600">
        {{ t("members.memberCount", group.members.length) }}
        <template v-if="group.volunteers.length"> · {{ t("members.potentialVolunteerCount", group.volunteers.length) }}</template>
      </span>
      <UiIconButton
        v-if="group.team && canAddToTeam"
        size="sm"
        :label="t('teams.addMemberTo', { team: group.team.name })"
        @click="emit('addToTeam', group.team.id)"
      >
        <Plus class="size-4" />
      </UiIconButton>
      <!-- Same slot width as the add button, so every group's count lines up. -->
      <span v-else-if="canAddToTeam" class="size-8 shrink-0" aria-hidden="true" />
    </div>

    <p v-if="!group.members.length && !group.volunteers.length" class="px-5 py-6 text-center text-sm text-slate-600">
      {{ t("teams.noMembers") }}
    </p>
    <ul v-else class="divide-y divide-slate-100">
      <li
        v-for="entry in group.members"
        :key="entry.membership.id"
        class="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3 sm:flex-nowrap sm:px-5"
        :class="entry.membership.status === 'suspended' ? 'bg-slate-50/70' : ''"
        data-testid="member-row"
      >
        <span class="grid size-9 shrink-0 place-items-center rounded-full bg-primary-50 text-sm font-bold text-primary-700" aria-hidden="true">
          {{ initial(entry.membership.user_name) }}
        </span>
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
            <p class="truncate font-medium">{{ entry.membership.user_name }}</p>
            <UiBadge v-if="entry.membership.is_owner" variant="primary">{{ t("members.owner") }}</UiBadge>
            <UiBadge v-if="entry.is_lead" variant="warning"><Star class="size-3" aria-hidden="true" /> {{ t("teams.lead") }}</UiBadge>
            <span v-if="teamRole(entry)" class="text-xs text-slate-600">· {{ teamRole(entry) }}</span>
          </div>
          <p class="truncate text-xs text-slate-600">{{ entry.membership.user_email }}</p>
        </div>
        <div class="flex flex-wrap items-center gap-1">
          <UiBadge v-for="role in shownRoles(entry.membership)" :key="role">{{ roleDisplayName(role, t) }}</UiBadge>
          <AdminMemberStatusBadge :status="entry.membership.status" />
        </div>
        <!-- Fixed-width menu slot: rows without actions keep their badges aligned with the rest. -->
        <div class="flex w-8 shrink-0 justify-end">
          <slot name="actions" :member="entry.membership" />
        </div>
      </li>

      <li
        v-for="v in group.volunteers"
        :key="`vol-${v.id}`"
        class="flex flex-wrap items-center gap-x-3 gap-y-2 border-l-2 border-amber-300 px-4 py-3 sm:flex-nowrap sm:px-5"
        data-testid="volunteer-row"
      >
        <span class="grid size-9 shrink-0 place-items-center overflow-hidden rounded-full bg-amber-50 text-sm font-bold text-amber-700" aria-hidden="true">
          <img v-if="v.photo_url" :src="v.photo_url" alt="" class="size-full object-cover" />
          <span v-else>{{ initial(v.full_name) }}</span>
        </span>
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-2">
            <NuxtLink :to="`/volunteers/${v.id}`" class="truncate font-medium hover:underline">{{ v.full_name }}</NuxtLink>
            <UiBadge variant="warning" :title="t('members.potentialVolunteerTooltip')">
              <Sparkles class="size-3" aria-hidden="true" /> {{ t("members.potentialBadge") }}
            </UiBadge>
            <span class="font-mono text-xs text-slate-600">{{ v.code }}</span>
          </div>
          <p class="truncate text-xs text-slate-600">{{ v.email }}</p>
        </div>
        <VolunteerStatusBadge :status="v.status" />
        <span class="w-8 shrink-0" aria-hidden="true" />
      </li>
    </ul>
  </UiCard>
</template>
