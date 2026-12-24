<script setup lang="ts">
import type { Membership, Role } from "~/types";
import { roleDisplayDescription, roleDisplayName } from "~/utils/permissions";

// Tick the roles a member should hold; saving assigns/unassigns the difference.
const props = defineProps<{
  open: boolean;
  member: Membership | null;
  roles: Role[];
  charityId: string;
  grantableLevel: number;
}>();
const emit = defineEmits<{ close: []; saved: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const selected = ref<string[]>([]);
const saving = ref(false);

const sortedRoles = computed(() => [...props.roles].sort((a, b) => b.hierarchy_level - a.hierarchy_level));
const current = computed(() => {
  const m = props.member;
  if (!m) return [];
  return m.role_ids?.length ? [...m.role_ids] : props.roles.filter((r) => m.roles.includes(r.name)).map((r) => r.id);
});

watch(
  () => [props.open, props.member?.id] as const,
  ([open]) => {
    if (open) selected.value = [...current.value];
  },
  { immediate: true },
);

const locked = (role: Role) => role.hierarchy_level >= props.grantableLevel;
const changed = computed(() => {
  const now = new Set(selected.value);
  const before = new Set(current.value);
  return now.size !== before.size || [...now].some((id) => !before.has(id));
});

async function save() {
  if (!props.member) return;
  const before = new Set(current.value);
  const now = new Set(selected.value);
  const toAdd = [...now].filter((id) => !before.has(id));
  const toRemove = [...before].filter((id) => !now.has(id));
  saving.value = true;
  // One charity and one member for the whole save, even if the dialog's props change while it runs.
  const charityId = props.charityId;
  const membershipId = props.member.id;
  try {
    for (const role_id of toAdd) {
      await api.post(`/rbac/charities/${charityId}/assign-role`, { membership_id: membershipId, role_id });
    }
    for (const role_id of toRemove) {
      await api.post(`/rbac/charities/${charityId}/unassign-role`, { membership_id: membershipId, role_id });
    }
    toast.success(t("members.rolesSaved"));
    emit("saved");
  } catch (err) {
    toast.error(api.resolveError(err));
    // Part of the change may have gone through; reload so the list tells the truth.
    emit("saved");
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiModal
    :open="open"
    :title="t('members.editRolesFor', { name: member?.user_name ?? '' })"
    :description="t('members.editRolesHint')"
    :dirty="changed"
    :guard="false"
    @close="emit('close')"
  >
    <form id="member-roles-form" class="space-y-2" @submit.prevent="save">
      <label
        v-for="role in sortedRoles"
        :key="role.id"
        class="flex items-start gap-3 rounded-xl border border-border p-3 transition-colors duration-150"
        :class="locked(role) ? 'bg-muted/40' : 'cursor-pointer hover:bg-muted/50'"
        data-testid="member-role-option"
      >
        <input v-model="selected" type="checkbox" :value="role.id" :disabled="locked(role)" class="mt-0.5 size-4 rounded border-input" />
        <span class="min-w-0 flex-1">
          <span class="flex flex-wrap items-center gap-2 text-sm font-medium">
            {{ roleDisplayName(role.name, t, role.is_system) }}
            <UiBadge v-if="role.is_default">{{ t("roles.defaultRole") }}</UiBadge>
          </span>
          <span v-if="role.description" class="block text-xs text-slate-600">{{ roleDisplayDescription(role, t) }}</span>
          <span v-if="locked(role)" class="block text-xs text-amber-700">{{ t("members.roleAboveYou") }}</span>
        </span>
      </label>
      <p v-if="!selected.length" class="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800" role="status">{{ t("members.noRoleWarning") }}</p>
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton type="submit" form="member-roles-form" :loading="saving" :disabled="!changed" data-testid="member-roles-save">{{ t("common.save") }}</UiButton>
    </template>
  </UiModal>
</template>
