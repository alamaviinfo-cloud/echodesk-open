<script setup lang="ts">
import { Pencil, Trash2, Users } from "lucide-vue-next";
import UiDrawer from "~/components/ui/Drawer.vue";
import type { Membership, Role } from "~/types";
import type { RecordPanel } from "~/composables/useRecordPanel";
import { roleDisplayDescription, roleDisplayName, type ModuleSummary } from "~/utils/permissions";

/**
 * One role beside the cards (`?item=<role id>`, up and down through the cards). No read of its own: the page passes
 * the role it loaded for the current organization, so a switch shows nothing of the previous one. Edit and delete sit
 * at the foot, behind the permissions the page decides (`canEdit`, `canDelete`). `members` is the team list, or `null`
 * when the viewer may not read it.
 */
const props = defineProps<{ panel: RecordPanel; role: Role | null; summary: ModuleSummary[]; ready: boolean; canEdit: boolean; canDelete: boolean; members?: Membership[] | null }>();
const emit = defineEmits<{ edit: [role: Role]; delete: [role: Role] }>();
const holders = computed(() => (props.role && props.members ? props.members.filter((m) => m.status === "active" && (m.role_ids ?? []).includes(props.role!.id)) : []));

const { t } = useI18n();
const title = computed(() => (props.role ? roleDisplayName(props.role.name, t, props.role.is_system) : t("roles.title")));
</script>

<template>
  <UiDrawer :open="panel.isOpen.value" :title="title" width-class="sm:w-[480px]" :panel="panel" @close="panel.close()">
    <div class="custom-scrollbar flex-1 space-y-v2-16 overflow-y-auto overscroll-contain px-v2-24 py-v2-16" data-testid="role-cam-panel">
      <template v-if="role">
        <p v-if="roleDisplayDescription(role, t)" class="text-v2-body-sm text-v2-text">{{ roleDisplayDescription(role, t) }}</p>
        <div class="flex flex-wrap items-center gap-v2-8">
          <UiStatusBadge :family="role.is_system ? 'brand' : 'draft'" :label="role.is_system ? t('roles.systemRole') : t('roles.customRole')" />
          <UiStatusBadge v-if="role.is_default" family="active" :label="t('roles.defaultRole')" />
          <span class="inline-flex items-center gap-v2-4 text-v2-body-sm text-v2-muted" data-testid="role-cam-members">
            <Users class="size-4" aria-hidden="true" /> {{ t("roles.membersWithRole", role.member_count ?? 0) }}
          </span>
        </div>
        <section v-if="members && holders.length" data-testid="role-cam-holders">
          <h3 class="mb-v2-8 text-v2-body font-v2-strong text-v2-strong">{{ t("roles.cam.holders") }}</h3>
          <ul class="flex flex-wrap gap-v2-8 text-v2-body-sm text-v2-text">
            <li v-for="m in holders" :key="m.id" class="rounded-full bg-v2-subtle px-v2-8 py-0.5">{{ m.user_name || m.user_email }}</li>
          </ul>
        </section>
        <section>
          <h3 class="mb-v2-8 text-v2-body font-v2-strong text-v2-strong">{{ t("roles.permissions") }}</h3>
          <ul class="space-y-v2-4 text-v2-body-sm text-v2-text" data-testid="role-cam-summary">
            <li v-for="line in summary" :key="line.key">
              <span class="font-v2-strong">{{ line.label }}:</span> {{ line.full ? t("roles.fullAccess") : line.actions.join(", ") }}
            </li>
            <li v-if="!summary.length" class="text-v2-muted">{{ t("roles.noPermissions") }}</li>
          </ul>
        </section>
      </template>
      <p v-else-if="ready && panel.isOpen.value" class="text-v2-body-sm text-v2-muted" data-testid="role-cam-missing">{{ t("roles.cam.notInList") }}</p>
    </div>
    <div v-if="role && (canEdit || canDelete)" class="cam-panel-foot flex flex-wrap items-center gap-v2-8">
      <span v-if="canDelete && role.member_count" class="me-auto text-v2-caption text-v2-muted" data-testid="role-cam-delete-note">{{ t("roles.cam.deleteNote", role.member_count) }}</span>
      <UiButton v-if="canDelete" variant="destructive" :class="role.member_count ? '' : 'me-auto'" data-testid="role-cam-delete" @click="emit('delete', role)">
        <Trash2 class="size-4" aria-hidden="true" /> {{ t("common.delete") }}
      </UiButton>
      <UiButton v-if="canEdit" class="ms-auto" data-testid="role-cam-edit" @click="emit('edit', role)">
        <Pencil class="size-4" aria-hidden="true" /> {{ t("common.edit") }}
      </UiButton>
    </div>
  </UiDrawer>
</template>
