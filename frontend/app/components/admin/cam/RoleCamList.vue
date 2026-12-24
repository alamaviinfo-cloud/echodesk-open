<script setup lang="ts">
import { Check, Users } from "lucide-vue-next";
import type { Role } from "~/types";
import type { RecordPanel } from "~/composables/useRecordPanel";
import RoleKeyRing from "~/components/admin/cam/RoleKeyRing.vue";
import { roleDisplayDescription, roleDisplayName, type ModuleSummary, type PermissionModule } from "~/utils/permissions";
import { levelOf, levelsOf } from "~/utils/roleLevels";

/**
 * The role cards: each opens the role in the side panel (`?item=<role id>`, `RoleCamPanel`); the open card carries
 * `aria-current`, and the card a save just touched shows a small check (`savedId`). Nothing here edits or deletes.
 * Each card leads with the role's key ring (`RoleKeyRing`, one tooth per module) and says how many modules it opens.
 */
const props = defineProps<{ roles: Role[]; summaries: Map<string, ModuleSummary[]>; panel: RecordPanel; savedId: string | null; catalog: PermissionModule[] }>();

const { t } = useI18n();
const VISIBLE = 3;
const lines = (role: Role) => (props.summaries.get(role.id) ?? []).slice(0, VISIBLE);
const more = (role: Role) => Math.max(0, (props.summaries.get(role.id) ?? []).length - VISIBLE);
const leveled = computed(() => props.catalog.filter((module) => levelsOf(module).length));
const openModules = (role: Role) => {
  const granted = new Set(role.permissions);
  return leveled.value.filter((module) => levelOf(module, granted) !== "none").length;
};
</script>

<template>
  <ul class="grid grid-cols-1 gap-v2-12 md:grid-cols-2 xl:grid-cols-3" data-testid="role-cam-list">
    <li v-for="role in roles" :key="role.id" class="cam-role-card-wrap">
      <button
        type="button"
        class="cam-role-card flex size-full flex-col gap-v2-8 rounded-v2-md border border-v2-border bg-v2-surface p-v2-16 text-start aria-[current=true]:border-v2-brand aria-[current=true]:bg-v2-brand-soft"
        :aria-current="panel.id.value === role.id ? 'true' : undefined"
        :data-role="role.id"
        data-testid="role-cam-card"
        @click="panel.open(role.id)"
      >
        <span class="flex items-start gap-v2-12">
          <RoleKeyRing :modules="catalog" :permissions="role.permissions" :size="52" class="-ms-v2-4 -mt-v2-4" />
          <span class="min-w-0 flex-1">
            <span class="block break-words text-v2-body font-v2-strong text-v2-strong">{{ roleDisplayName(role.name, t, role.is_system) }}</span>
            <span class="line-clamp-2 block text-v2-caption text-v2-muted">{{ roleDisplayDescription(role, t) }}</span>
          </span>
          <span v-if="savedId === role.id" :key="`saved-${role.id}`" class="cam-role-saved grid size-6 shrink-0 place-items-center rounded-full bg-v2-done-surface text-v2-done" data-testid="role-cam-saved">
            <Check class="size-4" aria-hidden="true" />
            <span class="sr-only">{{ t("roles.cam.saved") }}</span>
          </span>
        </span>
        <span class="flex-1 text-v2-body-sm text-v2-text">
          <span v-for="line in lines(role)" :key="line.key" class="block truncate">
            <span class="font-v2-strong">{{ line.label }}:</span> {{ line.full ? t("roles.fullAccess") : line.actions.join(", ") }}
          </span>
          <span v-if="more(role)" class="block text-v2-caption text-v2-muted">{{ t("roles.moreModules", more(role)) }}</span>
          <span v-if="!(summaries.get(role.id) ?? []).length" class="block text-v2-muted">{{ t("roles.noPermissions") }}</span>
        </span>
        <span class="flex flex-wrap items-center gap-v2-8 text-v2-caption text-v2-muted">
          <span v-if="leveled.length" class="tabular-nums" data-testid="role-cam-modules">{{ t("roles.keyring.modules", { n: openModules(role), m: leveled.length }) }}</span>
          <span v-if="role.member_count !== undefined" class="inline-flex items-center gap-v2-4"><Users class="size-3.5" aria-hidden="true" /> {{ t("roles.membersWithRole", role.member_count) }}</span>
          <UiStatusBadge class="ms-auto" :family="role.is_system ? 'brand' : 'draft'" :label="role.is_system ? t('roles.systemRole') : t('roles.customRole')" />
        </span>
      </button>
    </li>
  </ul>
</template>
