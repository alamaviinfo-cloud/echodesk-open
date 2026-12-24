<script setup lang="ts">
import { Plus, Star, Trash2, X } from "lucide-vue-next";
import type { Membership, Team } from "~/types";
import { teamColorClasses } from "~/utils/teamColors";

// Team administration: pick a team, add/remove people, mark leads, create or
// delete teams. Emits `changed` so the page reloads its lists.
const props = defineProps<{ open: boolean; teams: Team[]; members: Membership[]; charityId: string; initialTeamId?: string | null }>();
const emit = defineEmits<{ close: []; changed: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const charity = useCharity();

const activeTeamId = ref<string | null>(null);
const showAddMember = ref(false);
const showCreateTeam = ref(false);
const draft = reactive({ membership_id: "", role: "", is_lead: false });

const canAssign = computed(() => charity.hasPermission("teams.assign_members"));
const activeTeam = computed(() => props.teams.find((tm) => tm.id === activeTeamId.value) ?? null);
const available = computed(() => {
  const taken = new Set(activeTeam.value?.members.map((m) => m.membership_id) ?? []);
  return props.members
    .filter((m) => !taken.has(m.id) && m.status === "active")
    .map((m) => ({ value: m.id, label: `${m.user_name} (${m.user_email})` }));
});

watch(() => props.open, (open) => {
  if (!open) return;
  activeTeamId.value = props.initialTeamId ?? null;
  showAddMember.value = !!props.initialTeamId;
});

function selectTeam(id: string) {
  activeTeamId.value = id;
  showAddMember.value = false;
}

async function run(action: () => Promise<unknown>) {
  try {
    await action();
    emit("changed");
    return true;
  } catch (err) {
    toast.error(api.resolveError(err));
    return false;
  }
}

async function addMember() {
  if (!activeTeam.value || !draft.membership_id) return;
  const ok = await run(() => api.post(`/charities/${props.charityId}/teams/${activeTeam.value!.id}/members`, { ...draft }));
  if (ok) {
    Object.assign(draft, { membership_id: "", role: "", is_lead: false });
    showAddMember.value = false;
  }
}

async function removeMember(memberId: string) {
  if (!activeTeam.value) return;
  if (!(await dialog.confirm({ message: t("teams.removeMemberConfirm"), danger: true, confirmText: t("common.remove") }))) return;
  await run(() => api.delete(`/charities/${props.charityId}/teams/${activeTeam.value!.id}/members/${memberId}`));
}

async function toggleLead(memberId: string, isLead: boolean) {
  if (!activeTeam.value) return;
  await run(() => api.patch(`/charities/${props.charityId}/teams/${activeTeam.value!.id}/members/${memberId}`, { is_lead: !isLead }));
}

async function deleteTeam(team: Team) {
  if (!(await dialog.confirm({ message: t("teams.deleteConfirm"), danger: true, confirmText: t("common.delete") }))) return;
  const ok = await run(() => api.delete(`/charities/${props.charityId}/teams/${team.id}`));
  if (ok) {
    activeTeamId.value = null;
    toast.success(t("teams.deleted"));
  }
}

function onTeamCreated(team: Team) {
  showCreateTeam.value = false;
  activeTeamId.value = team.id;
  emit("changed");
}
</script>

<template>
  <UiModal :open="open" size="lg" :title="t('teams.manage')" :guard="false" @close="emit('close')">
    <div class="grid min-h-[20rem] grid-cols-1 gap-4 md:grid-cols-[14rem_minmax(0,1fr)]">
      <nav class="space-y-1 md:border-r md:pr-4" :aria-label="t('teams.title')">
        <button
          v-for="team in teams"
          :key="team.id"
          type="button"
          class="flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :class="activeTeamId === team.id ? 'bg-primary-100 font-medium text-primary-700' : 'hover:bg-slate-50'"
          :aria-current="activeTeamId === team.id ? 'true' : undefined"
          data-testid="manage-team"
          @click="selectTeam(team.id)"
        >
          <span class="flex min-w-0 items-center gap-2">
            <span class="size-2 shrink-0 rounded-full" :class="teamColorClasses(team.color).dot" aria-hidden="true" />
            <span class="truncate">{{ team.name }}</span>
          </span>
          <span class="text-xs tabular-nums text-slate-600">{{ team.members_count }}</span>
        </button>
        <UiButton v-if="charity.hasPermission('teams.create')" variant="ghost" size="sm" class="mt-2 w-full justify-start" @click="showCreateTeam = true">
          <Plus class="size-4" /> {{ t("teams.newTeam") }}
        </UiButton>
      </nav>

      <section v-if="activeTeam" class="min-w-0">
        <div class="mb-3 flex flex-wrap items-start justify-between gap-2">
          <div class="min-w-0">
            <div class="flex items-center gap-2">
              <h3 class="text-base font-semibold">{{ activeTeam.name }}</h3>
              <UiBadge v-if="activeTeam.is_system">{{ t("teams.system") }}</UiBadge>
            </div>
            <p v-if="activeTeam.description" class="text-xs text-slate-600">{{ activeTeam.description }}</p>
          </div>
          <div class="flex gap-1">
            <UiButton v-if="canAssign" variant="outline" size="sm" data-testid="team-add-member" @click="showAddMember = !showAddMember">
              <Plus class="size-4" /> {{ t("teams.addMember") }}
            </UiButton>
            <UiIconButton
              v-if="charity.hasPermission('teams.delete') && !activeTeam.is_system"
              size="sm"
              variant="danger"
              :label="t('teams.deleteNamed', { team: activeTeam.name })"
              @click="deleteTeam(activeTeam)"
            >
              <Trash2 class="size-4" />
            </UiIconButton>
          </div>
        </div>

        <form v-if="showAddMember" class="mb-3 space-y-3 rounded-xl border bg-slate-50/50 p-3" @submit.prevent="addMember">
          <UiFormField :label="t('members.singularLabel')">
            <UiSelect v-model="draft.membership_id" :options="available" :placeholder="t('common.selectPlaceholder')" data-testid="team-member-select" />
          </UiFormField>
          <UiFormField :label="t('teams.roleInTeam')">
            <UiInput v-model="draft.role" :placeholder="t('teams.roleInTeamPlaceholder')" />
          </UiFormField>
          <label class="inline-flex items-center gap-2 text-sm">
            <input v-model="draft.is_lead" type="checkbox" class="size-4 rounded border-input" />
            {{ t("teams.markAsLead") }}
          </label>
          <div class="flex justify-end gap-2">
            <UiButton variant="outline" size="sm" @click="showAddMember = false">{{ t("common.cancel") }}</UiButton>
            <UiButton type="submit" size="sm" :disabled="!draft.membership_id">{{ t("common.add") }}</UiButton>
          </div>
        </form>

        <p v-if="!activeTeam.members.length" class="py-8 text-center text-sm text-slate-600">{{ t("teams.noMembers") }}</p>
        <ul v-else class="space-y-1">
          <li v-for="tm in activeTeam.members" :key="tm.id" class="flex items-center gap-3 rounded-lg px-3 py-2 hover:bg-slate-50">
            <span class="grid size-7 shrink-0 place-items-center rounded-full bg-primary-50 text-xs font-bold text-primary-700" aria-hidden="true">
              {{ tm.user_name.charAt(0).toLocaleUpperCase() }}
            </span>
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm font-medium">{{ tm.user_name }}</p>
              <p class="truncate text-xs text-slate-600">{{ tm.role || tm.user_email }}</p>
            </div>
            <button
              v-if="canAssign"
              type="button"
              class="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              :class="tm.is_lead ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'"
              :aria-pressed="tm.is_lead"
              @click="toggleLead(tm.id, tm.is_lead)"
            >
              <Star v-if="tm.is_lead" class="size-3" aria-hidden="true" />
              {{ tm.is_lead ? t("teams.lead") : t("teams.makeLead") }}
            </button>
            <UiIconButton
              v-if="canAssign"
              size="sm"
              variant="danger"
              :label="t('teams.removeMemberNamed', { name: tm.user_name })"
              @click="removeMember(tm.id)"
            >
              <X class="size-4" />
            </UiIconButton>
          </li>
        </ul>
      </section>
      <p v-else class="grid place-items-center text-center text-sm text-slate-600">{{ t("teams.selectATeam") }}</p>
    </div>

    <AdminCreateTeamModal :open="showCreateTeam" :charity-id="charityId" @close="showCreateTeam = false" @created="onTeamCreated" />
  </UiModal>
</template>
