<script setup lang="ts">
import { useDelayedLoading } from "~/composables/useDelayedLoading";
import { Plus, ShieldCheck } from "lucide-vue-next";
import type { Permission, Role } from "~/types";
import AdminSuggestedRolesSection from "~/components/admin/AdminSuggestedRolesSection.vue";
import AdminRoleHistoryStrip from "~/components/admin/AdminRoleHistoryStrip.vue";
import RoleCamList from "~/components/admin/cam/RoleCamList.vue";
import RoleCamPanel from "~/components/admin/cam/RoleCamPanel.vue";
import { useRoleHistory } from "~/composables/useRoleHistory";
import { useRecordPanel } from "~/composables/useRecordPanel";
import type { RoleDraft } from "~/utils/suggestedRoles";
import { groupPermissions, permissionLabels, roleDisplayName, summarizePermissions } from "~/utils/permissions";
import { useReturnLink } from "~/composables/useReturnLink";

definePageMeta({ middleware: "auth" });

const { t, te } = useI18n();
const dialog = useConfirm();
const api = useApi();
const charity = useCharity();
const toast = useToast();
usePageTitle(computed(() => t("roles.title")));
const back = useReturnLink(() => ({ to: "/settings", label: t("nav.settings") }), "/settings");

const charityId = computed(() => charity.current.value?.id ?? "");
const roles = ref<Role[]>([]);
const permissions = ref<Permission[]>([]);
const loading = ref(true);
const skeleton = useDelayedLoading(loading);
const loadFailed = ref(false);
const editorOpen = ref(false);
const editing = ref<Role | null>(null);
const suggestedRef = ref<InstanceType<typeof AdminSuggestedRolesSection> | null>(null);
const history = useRoleHistory();
// A suggested role pre-fills a new one (created through the same role API).
const preset = ref<RoleDraft | null>(null);
const labels = permissionLabels((k) => t(k), (k) => te(k));
const catalog = computed(() => groupPermissions(permissions.value));
const summaries = computed(() => new Map(roles.value.map((r) => [r.id, summarizePermissions(r.permissions, catalog.value, labels)])));

// Cards open the role beside them (`?item=<role id>`).
const panel = useRecordPanel({ ids: () => roles.value.map((role) => role.id) });
const openRole = computed(() => roles.value.find((role) => role.id === panel.id.value) ?? null);
const savedId = ref<string | null>(null);

// Tenant: a charity switch drops the previous organization's roles, dialogs and late answers in the
// same tick, then reads the new one's (the read checks nothing before its first await).
let ticket = 0;
watch(charityId, (id, before) => {
  if (!before || id === before) return;
  ticket += 1;
  editorOpen.value = false;
  editing.value = null;
  preset.value = null;
  savedId.value = null;
  roles.value = [];
  loading.value = true;
}, { flush: "sync" });
watch(charityId, (id, before) => {
  if (id && before && id !== before) void load();
});

onMounted(() => {
  void load();
  void history.load();
  void history.loadMembers();
});

async function load() {
  if (!charityId.value) return;
  const mine = ++ticket;
  try {
    const [r, p] = await Promise.all([
      api.get<Role[]>(`/rbac/charities/${charityId.value}/roles`),
      api.get<Permission[]>("/rbac/permissions"),
    ]);
    if (mine !== ticket) return;
    roles.value = r;
    permissions.value = p;
    loadFailed.value = false;
  } catch (err) {
    if (mine !== ticket) return;
    // A failed refresh keeps the cards already on screen.
    if (roles.value.length) toast.error(api.resolveError(err));
    else loadFailed.value = true;
  } finally {
    if (mine === ticket) loading.value = false;
  }
}

function openCreate() {
  editing.value = null;
  preset.value = null;
  editorOpen.value = true;
}

function openEdit(role: Role) {
  editing.value = role;
  editorOpen.value = true;
}

function openRoleById(roleId: string) {
  const found = roles.value.find((role) => role.id === roleId);
  if (found) openEdit(found);
}

function openSuggestedDraft(draft: RoleDraft) {
  editing.value = null;
  preset.value = draft;
  editorOpen.value = true;
}

async function onSaved() {
  // The editor's own role when the editor saved; a suggested role's create has no role being edited.
  const touched = editorOpen.value ? (editing.value?.id ?? null) : null;
  editorOpen.value = false;
  const before = new Set(roles.value.map((role) => role.id));
  const id = charityId.value;
  await load();
  if (id !== charityId.value) return;
  // The card the save touched (or the new one) shows the saved check once.
  savedId.value = touched ?? roles.value.find((role) => !before.has(role.id))?.id ?? null;
  await suggestedRef.value?.reload?.();
  void history.load();
}

async function deleteRole(role: Role) {
  const id = charityId.value;
  const message = role.member_count
    ? t("roles.deleteConfirmWithMembers", { name: roleDisplayName(role.name, t, role.is_system), n: role.member_count })
    : t("roles.deleteConfirm");
  const subject = { subject: roleDisplayName(role.name, t, role.is_system), verb: t("common.delete") };
  if (!(await dialog.confirm({ message, danger: true, confirmText: t("common.delete"), ...subject }))) return;
  if (id !== charityId.value) return;
  try {
    await api.delete(`/rbac/charities/${id}/roles/${role.id}`);
    if (id !== charityId.value) return;
    if (panel.id.value === role.id) panel.close();
    roles.value = roles.value.filter((r) => r.id !== role.id);
    void suggestedRef.value?.reload?.();
    void history.load();
    toast.success(t("roles.roleDeleted"));
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}
</script>

<template>
  <div>
    <PageHeader :title="t('roles.title')" :back-to="back?.to" :back-label="back?.label" :description="t('roles.subtitle')" :icon="ShieldCheck">
      <template #actions>
        <UiButton v-if="charity.hasPermission('roles.create')" data-testid="role-create" @click="openCreate">
          <Plus class="size-4" /> {{ t("roles.createRole") }}
        </UiButton>
      </template>
    </PageHeader>

    <UiSkeletonList v-if="skeleton" variant="cards" :rows="3" />
    <UiErrorState v-else-if="loadFailed" @retry="load" />
    <template v-else>
      <AdminSuggestedRolesSection
        ref="suggestedRef"
        :roles="roles"
        :permissions="permissions"
        :charity-id="charityId"
        :can-edit="charity.hasPermission('roles.edit')"
        @created="onSaved"
        @customize="openSuggestedDraft"
        @open-existing="openRoleById"
      />
      <EmptyState v-if="!roles.length" :title="t('roles.noRoles')" />
      <RoleCamList v-else :roles="roles" :summaries="summaries" :panel="panel" :saved-id="savedId" :catalog="catalog" />
      <AdminRoleHistoryStrip :history="history" />
    </template>

    <AdminRoleEditorModal
      :open="editorOpen"
      :role="editing"
      :permissions="permissions"
      :charity-id="charityId"
      :roles="roles"
      :preset="preset"
      @close="editorOpen = false"
      @saved="onSaved"
    />
    <RoleCamPanel
      :panel="panel"
      :role="openRole"
      :summary="openRole ? summaries.get(openRole.id) ?? [] : []"
      :ready="!loading"
      :can-edit="charity.hasPermission('roles.edit')"
      :can-delete="!!openRole && !openRole.is_system && charity.hasPermission('roles.delete')"
      :members="history.members.value"
      @edit="openEdit"
      @delete="deleteRole"
    />
  </div>
</template>
