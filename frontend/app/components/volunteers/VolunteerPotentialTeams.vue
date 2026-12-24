<script setup lang="ts">
import { Crown, Plus, UsersRound, X } from "lucide-vue-next";
import type { Team, Volunteer } from "~/types";
import { teamColorClasses } from "~/utils/teamColors";

// Teams this volunteer may be deployed to; the button adds the volunteer to another team.
const props = defineProps<{
  charityId: string;
  volunteer: Volunteer;
  canEdit: boolean;
  teams: Team[];
}>();

const emit = defineEmits<{ updated: [volunteer: Volunteer] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();

const showForm = ref(false);
const draft = reactive({ team_id: "", role: "", is_lead: false });

const base = computed(() => `/charities/${props.charityId}/volunteers/${props.volunteer.id}/teams`);

const teamOptions = computed(() => {
  const taken = new Set(props.volunteer.teams.map((tm) => tm.team_id));
  return props.teams.filter((tm) => !taken.has(tm.id)).map((tm) => ({ value: tm.id, label: tm.name }));
});

async function run(request: () => Promise<Volunteer>): Promise<boolean> {
  try {
    emit("updated", await request());
    return true;
  } catch (err) {
    toast.error(api.resolveError(err));
    return false;
  }
}

async function addTeam() {
  if (!draft.team_id) return;
  if (await run(() => api.post<Volunteer>(base.value, { ...draft }))) {
    showForm.value = false;
    Object.assign(draft, { team_id: "", role: "", is_lead: false });
  }
}

function removeTeam(membershipId: string) {
  return run(() => api.delete<Volunteer>(`${base.value}/${membershipId}`));
}

function toggleLead(membershipId: string, current: boolean) {
  return run(() => api.patch<Volunteer>(`${base.value}/${membershipId}`, { is_lead: !current }));
}
</script>

<template>
  <UiCard class="space-y-3 p-5" data-testid="volunteer-potential-teams">
    <div class="flex items-center justify-between gap-2">
      <h2 class="flex items-center gap-2 font-semibold">
        <UsersRound class="size-4 text-violet-500" aria-hidden="true" />
        {{ t("volunteers.potentialTeams") }}
      </h2>
      <UiButton
        v-if="canEdit && teamOptions.length > 0"
        variant="outline"
        size="sm"
        class="-my-1.5"
        :aria-expanded="showForm"
        data-testid="potential-teams-toggle"
        @click="showForm = !showForm"
      >
        <Plus class="size-3.5" /> {{ t("volunteers.addToTeam") }}
      </UiButton>
    </div>
    <p class="text-xs text-muted-foreground">{{ t("volunteers.potentialTeamsHint") }}</p>
    <ul v-if="volunteer.teams.length" class="space-y-1.5">
      <li v-for="tm in volunteer.teams" :key="tm.id" class="flex items-center gap-2 rounded-md bg-slate-50 px-2 py-1.5">
        <span class="inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium" :class="teamColorClasses(tm.color).badge">
          {{ tm.team_name }}
        </span>
        <span v-if="tm.role" class="truncate text-xs text-muted-foreground">· {{ tm.role }}</span>
        <button
          v-if="canEdit"
          type="button"
          class="ml-auto inline-flex items-center gap-1 rounded px-2 py-1 text-xs transition-colors"
          :class="tm.is_lead ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'"
          :aria-pressed="tm.is_lead"
          @click="toggleLead(tm.id, tm.is_lead)"
        >
          <Crown v-if="tm.is_lead" class="size-3" aria-hidden="true" />
          {{ tm.is_lead ? t("teams.lead") : t("teams.makeLead") }}
        </button>
        <span v-else-if="tm.is_lead" class="ml-auto inline-flex items-center gap-1 text-xs text-amber-800">
          <Crown class="size-3" aria-hidden="true" /> {{ t("teams.lead") }}
        </span>
        <UiIconButton
          v-if="canEdit"
          size="sm"
          variant="danger"
          :label="t('common.removeItem', { name: tm.team_name })"
          @click="removeTeam(tm.id)"
        >
          <X class="size-3.5" />
        </UiIconButton>
      </li>
    </ul>
    <p v-else class="text-sm text-muted-foreground">—</p>
    <div v-if="showForm" class="space-y-2 border-t pt-3">
      <UiFormField :label="t('volunteers.team')">
        <UiSelect v-model="draft.team_id" :options="teamOptions" placeholder="—" />
      </UiFormField>
      <UiInput v-model="draft.role" :placeholder="t('teams.roleInTeamPlaceholder')" :aria-label="t('teams.roleInTeamPlaceholder')" />
      <label class="inline-flex items-center gap-2 text-sm">
        <input v-model="draft.is_lead" type="checkbox" class="rounded border-input" />
        {{ t("teams.markAsLead") }}
      </label>
      <div class="flex justify-end gap-2">
        <UiButton variant="outline" size="sm" @click="showForm = false">{{ t("common.cancel") }}</UiButton>
        <UiButton size="sm" :disabled="!draft.team_id" data-testid="potential-teams-add" @click="addTeam">{{ t("common.add") }}</UiButton>
      </div>
    </div>
  </UiCard>
</template>
