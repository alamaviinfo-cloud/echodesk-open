<script setup lang="ts">
import { useDelayedLoading } from "~/composables/useDelayedLoading";
import { isClient } from "~/utils/env";
import { camAnnounce } from "~/composables/useCamEcho";
import { LayoutGrid, List, Plus, Users, UsersRound } from "lucide-vue-next";
import type { Invitation, Membership, Role, Team, VolunteerListItem, VolunteerListResponse } from "~/types";
import { canActOn, grantableLevel, groupMembersByTeam } from "~/utils/memberGroups";
import { useModules } from "~/composables/useModules";
import { useReturnLink } from "~/composables/useReturnLink";

definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const dialog = useConfirm();
const api = useApi();
const charity = useCharity();
const modules = useModules();
const toast = useToast();
usePageTitle(computed(() => t("members.title")));
const back = useReturnLink(() => null, "/settings");

const charityId = computed(() => charity.current.value?.id ?? "");
const members = ref<Membership[]>([]);
const teams = ref<Team[]>([]);
const volunteers = ref<VolunteerListItem[]>([]);
const roles = ref<Role[]>([]);
const invitations = ref<Invitation[]>([]);
const loading = ref(true);
const loadFailed = ref(false);

const viewMode = ref<"grouped" | "list">("grouped");
const showInvite = ref(false);
const showTeams = ref(false);
const teamsInitialId = ref<string | null>(null);
const rolesFor = ref<Membership | null>(null);

const can = (codename: string) => charity.hasPermission(codename);
const canInvite = computed(() => can("members.invite"));
// Only the owner or an Admin may make a fresh invitation link (the server enforces it; this only hides the button).
const canRenewInviteLink = computed(() => charity.isOwner.value || charity.hasRole("Admin"));
const canManageTeams = computed(() => can("teams.assign_members") || can("teams.edit") || can("teams.create"));

// The team page shows people only; inviting, roles, status and teams are on the same page at `?tab=access`.
const route = useRoute();
const ACCESS_TAB_KEYS = ["access"];
const directoryOnly = computed(() => !ACCESS_TAB_KEYS.includes(String(route.query.tab ?? "")));
// Choose the view only once the organization's context is known, so the admin page never flashes before the people-only one.
const viewKnown = computed(() => charity.permissions.value !== null);
const skeleton = useDelayedLoading(() => loading.value || !viewKnown.value);
const canAdminister = computed(() => canInvite.value || canManageTeams.value || ["roles.assign", "members.manage", "members.remove"].some(can));

const named = (subject: string, verb: string) => ({ subject, verb });

// Tenant: a charity switch drops the previous organization's people, dialogs and late answers in the
// same tick, then reads the new one's in the normal flush (its `canInvite` check runs after `charity.load` has set the
// new permissions in the switch's own tick).
let ticket = 0;
watch(charityId, (id, before) => {
  if (!before || id === before) return;
  ticket += 1;
  showInvite.value = false;
  showTeams.value = false;
  rolesFor.value = null;
  members.value = [];
  teams.value = [];
  volunteers.value = [];
  roles.value = [];
  invitations.value = [];
  loading.value = true;
}, { flush: "sync" });
watch(charityId, (id, before) => {
  if (id && before && id !== before) void load();
});

const me = computed(() => members.value.find((m) => m.id === charity.permissions.value?.membership_id) ?? null);
const myGrantableLevel = computed(() => grantableLevel(me.value, roles.value));
const groups = computed(() => groupMembersByTeam(members.value, teams.value, volunteers.value));

/** What the signed-in person may do to `member` (permission + hierarchy, same rules as the API). */
function allowed(member: Membership) {
  const reachable = canActOn(member, me.value, roles.value);
  return {
    canAssignRoles: reachable && can("roles.assign"),
    canManage: reachable && can("members.manage"),
    canRemove: reachable && can("members.remove"),
  };
}

onMounted(() => {
  void load();
});

async function load() {
  if (!charityId.value) return;
  const id = charityId.value;
  const mine = ++ticket;
  const [m, tm, vols, r, inv] = await Promise.allSettled([
    api.get<Membership[]>(`/charities/${id}/members`),
    api.get<Team[]>(`/charities/${id}/teams`),
    modules.hasModule("volunteers")
      ? api.get<VolunteerListResponse>(`/charities/${id}/volunteers?limit=100`)
      : Promise.resolve<VolunteerListResponse>({ count: 0, results: [] }),
    api.get<Role[]>(`/rbac/charities/${id}/roles`),
    canInvite.value ? api.get<Invitation[]>(`/charities/${id}/invitations`) : Promise.resolve([]),
  ]);
  if (mine !== ticket) return;
  // Without the member list there is nothing to show; the rest only enriches it.
  // A failed refresh keeps the list already on screen.
  if (m.status === "fulfilled") {
    members.value = m.value;
    loadFailed.value = false;
  } else if (members.value.length) {
    toast.error(api.resolveError(m.reason));
  } else {
    loadFailed.value = true;
  }
  if (tm.status === "fulfilled") teams.value = tm.value;
  if (vols.status === "fulfilled") volunteers.value = vols.value.results;
  if (r.status === "fulfilled") roles.value = r.value;
  if (inv.status === "fulfilled") invitations.value = inv.value;
  loading.value = false;
}


async function setStatus(member: Membership, status: "active" | "suspended") {
  const id = charityId.value;
  if (status === "suspended") {
    const ok = await dialog.confirm({
      title: t("members.suspendTitle", { name: member.user_name }),
      message: t("members.suspendConfirm"),
      confirmText: t("members.suspend"),
      danger: true,
      ...named(member.user_name, t("members.suspend")),
    });
    if (!ok) return;
  }
  if (id !== charityId.value) return;
  try {
    const updated = await api.patch<Membership>(`/charities/${id}/members/${member.id}`, { status });
    if (id !== charityId.value) return;
    members.value = members.value.map((m) => (m.id === updated.id ? updated : m));
    toast.success(t(status === "suspended" ? "members.suspended" : "members.reactivated", { name: member.user_name }));
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

async function remove(member: Membership) {
  const id = charityId.value;
  const ok = await dialog.confirm({
    title: t("members.removeTitle", { name: member.user_name }),
    message: t("members.removeConfirm"),
    confirmText: t("members.remove"),
    danger: true,
    ...named(member.user_name, t("members.cam.removeVerb")),
  });
  if (!ok || id !== charityId.value) return;
  try {
    await api.delete(`/charities/${id}/members/${member.id}`);
    if (id !== charityId.value) return;
    members.value = members.value.filter((m) => m.id !== member.id);
    toast.success(t("members.removed", { name: member.user_name }));
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

async function revoke(invitation: Invitation) {
  const id = charityId.value;
  const ok = await dialog.confirm({
    message: t("members.revokeConfirm", { email: invitation.email }),
    confirmText: t("members.revokeConfirmButton"),
    cancelText: t("members.keepInvite"),
    danger: true,
    ...named(invitation.email, t("members.revokeConfirmButton")),
  });
  if (!ok || id !== charityId.value) return;
  try {
    await api.delete(`/charities/${id}/invitations/${invitation.id}`);
    if (id !== charityId.value) return;
    invitations.value = invitations.value.filter((i) => i.id !== invitation.id);
    toast.success(t("members.inviteRevoked"));
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

async function resendInvitation(invitation: Invitation) {
  try {
    const resent = await api.post<Invitation>(`/charities/${charityId.value}/invitations/${invitation.id}/resend`, {});
    // Without e-mail delivery the new link comes back once: put it on the clipboard to hand over.
    if (resent?.invite_url && isClient) {
      await navigator.clipboard?.writeText(resent.invite_url).catch(() => undefined);
      toast.success(t("members.inviteLinkCopied"));
    } else {
      toast.success(t("auth.invitations.resent", { email: invitation.email }));
    }
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

/** A new link replaces the old one at once: confirm, then put it on the clipboard (it comes back only this once). */
async function renewInviteLink(invitation: Invitation) {
  const ok = await dialog.confirm({
    message: t("members.newLinkConfirm", { email: invitation.email }),
    confirmText: t("members.newLinkConfirmButton"),
    cancelText: t("members.keepInvite"),
  });
  if (!ok) return;
  let url: string | null | undefined;
  try {
    url = (await api.post<Invitation>(`/charities/${charityId.value}/invitations/${invitation.id}/link`, {}))?.invite_url;
  } catch (err) {
    toast.error(api.resolveError(err));
    return;
  }
  const copied = !!url && isClient && !!navigator.clipboard && (await navigator.clipboard.writeText(url).then(() => true, () => false));
  if (copied) toast.success(t("members.newLinkCopied"));
  else toast.error(t("members.inviteLinkCopyFailed"));
}

function onInvited(invitation: Invitation) {
  invitations.value = [invitation, ...invitations.value.filter((i) => i.id !== invitation.id)];
  camAnnounce(invitation.id);
}

function openTeams(teamId: string | null = null) {
  teamsInitialId.value = teamId;
  showTeams.value = true;
}

async function onRolesSaved() {
  rolesFor.value = null;
  await load();
}
</script>

<template>
  <div>
    <PageHeader :title="t('members.title')" :back-to="back?.to" :back-label="back?.label" :description="t('members.subtitle')" :icon="Users">
      <template v-if="viewKnown" #actions>
        <div class="inline-flex h-10 rounded-lg border border-input bg-background p-0.5 shadow-sm" role="group" :aria-label="t('members.viewMode')">
          <button
            v-for="mode in (['grouped', 'list'] as const)"
            :key="mode"
            type="button"
            class="flex items-center gap-1.5 rounded-md px-3 text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            :class="viewMode === mode ? 'bg-primary-100 text-primary-700' : 'text-slate-600 hover:bg-slate-50'"
            :aria-pressed="viewMode === mode"
            @click="viewMode = mode"
          >
            <LayoutGrid v-if="mode === 'grouped'" class="size-4" aria-hidden="true" />
            <List v-else class="size-4" aria-hidden="true" />
            {{ mode === "grouped" ? t("members.viewGrouped") : t("members.viewList") }}
          </button>
        </div>
        <UiButton v-if="canManageTeams && !directoryOnly" variant="outline" @click="openTeams()">
          <UsersRound class="size-4" /> {{ t("teams.manage") }}
        </UiButton>
        <UiButton v-if="canInvite && !directoryOnly" data-testid="open-invite" @click="showInvite = true">
          <Plus class="size-4" /> {{ t("members.cam.invite") }}
        </UiButton>
      </template>
    </PageHeader>

    <p v-if="viewKnown && directoryOnly && canAdminister" class="mb-v2-16 text-v2-body-sm text-v2-muted" data-testid="members-access-link">
      {{ t("members.directory.accessHint") }}
      <NuxtLink to="/members?tab=access" class="font-v2-strong text-v2-brand-text hover:underline">{{ t("members.directory.accessLink") }}</NuxtLink>
    </p>
    <AdminPendingInvitations
      v-if="viewKnown && invitations.length && !directoryOnly"
      :invitations="invitations"
      :can-revoke="canInvite"
      :can-renew-link="canRenewInviteLink"
      @revoke="revoke"
      @resend="resendInvitation"
      @renew-link="renewInviteLink"
    />

    <UiSkeletonList v-if="skeleton" :rows="5" />
    <UiErrorState v-else-if="loadFailed" @retry="load" />
    <EmptyState v-else-if="members.length === 0" :title="t('members.noMembers')" />

    <div v-else-if="viewMode === 'grouped'" class="space-y-4">
      <AdminMemberTeamGroup
        v-for="group in groups"
        :key="group.team?.id ?? 'unassigned'"
        :group="group"
        :can-add-to-team="can('teams.assign_members')"
        @add-to-team="openTeams"
      >
        <template #actions="{ member }">
          <AdminMemberActionsMenu
            v-if="!directoryOnly"
            :member="member"
            v-bind="allowed(member)"
            @roles="rolesFor = member"
            @suspend="setStatus(member, 'suspended')"
            @reactivate="setStatus(member, 'active')"
            @remove="remove(member)"
          />
        </template>
      </AdminMemberTeamGroup>
    </div>

    <AdminMembersTable v-else :members="members">
      <template #actions="{ member }">
        <AdminMemberActionsMenu
          v-if="!directoryOnly"
          :member="member"
          v-bind="allowed(member)"
          @roles="rolesFor = member"
          @suspend="setStatus(member, 'suspended')"
          @reactivate="setStatus(member, 'active')"
          @remove="remove(member)"
        />
      </template>
    </AdminMembersTable>

    <AdminInviteMemberModal
      :open="showInvite"
      :roles="roles"
      :charity-id="charityId"
      :grantable-level="myGrantableLevel"
      @close="showInvite = false"
      @created="onInvited"
    />

    <AdminMemberRolesModal
      :open="!!rolesFor"
      :member="rolesFor"
      :roles="roles"
      :charity-id="charityId"
      :grantable-level="myGrantableLevel"
      @close="rolesFor = null"
      @saved="onRolesSaved"
    />

    <AdminTeamsManageModal
      :open="showTeams"
      :teams="teams"
      :members="members"
      :charity-id="charityId"
      :initial-team-id="teamsInitialId"
      @close="showTeams = false"
      @changed="load"
    />
  </div>
</template>
