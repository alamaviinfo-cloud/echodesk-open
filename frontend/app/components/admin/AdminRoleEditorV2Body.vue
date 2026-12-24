<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import type { Permission, Role } from "~/types";
import { roleDisplayName } from "~/utils/permissions";
import { OPEN_GUARD, type RoleGrantGuard } from "~/utils/roleGrantGuard";
import { assignableRoles } from "~/utils/roleLevels";
import { isSensitivePermission } from "~/utils/sensitivePermissions";

/**
 * The role editor's body: the level in words, the simple no access / sees / manages layer per module, the detailed
 * matrix with the sensitive permissions one by one, and a preview of the menu. `guard` keeps a non-owner from
 * switching on what they do not hold; the role API refuses it as well.
 */
const props = defineProps<{ permissions: Permission[]; roles: Role[]; roleId?: string; isSystem: boolean; guard?: RoleGrantGuard; levelError?: string }>();
const level = defineModel<number>("level", { required: true });
const selected = defineModel<string[]>("selected", { required: true });

const { t } = useI18n();
const detailsOpen = ref(false);
const can = computed(() => (props.guard ?? OPEN_GUARD).canGrant);
const ordinary = computed(() => props.permissions.filter((p) => !isSensitivePermission(p.codename)));
const assignable = computed(() => assignableRoles(props.roles, level.value, props.roleId).map((role) => roleDisplayName(role.name, t, role.is_system)));
</script>

<template>
  <div class="space-y-v2-16">
    <UiFormField :label="t('roles.assign.label')" :hint="t('roles.assign.hint')" :error="levelError">
      <UiInput v-model.number="level" type="number" min="0" max="99" class="max-w-32" :disabled="isSystem" data-testid="role-level" />
    </UiFormField>
    <p class="-mt-v2-8 text-v2-body-sm text-v2-text" data-testid="role-assignable">
      {{ assignable.length ? t("roles.assign.can", { roles: assignable.join(", ") }) : t("roles.assign.none") }}
    </p>

    <fieldset>
      <legend class="mb-v2-8 text-v2-body font-v2-strong text-v2-strong">{{ t("roles.levels.title") }}</legend>
      <AdminRoleModuleLevels v-model="selected" :permissions="permissions" :can-grant="can" @custom="detailsOpen = true" />
    </fieldset>

    <div>
      <button
        type="button"
        class="inline-flex min-h-11 items-center gap-v2-8 text-v2-body font-v2-strong text-v2-strong"
        :aria-expanded="detailsOpen"
        aria-controls="role-editor-details"
        data-testid="role-details-toggle"
        @click="detailsOpen = !detailsOpen"
      >
        {{ t("roles.details") }}
        <ChevronDown class="size-4 transition-transform duration-150" :class="detailsOpen && 'rotate-180'" aria-hidden="true" />
      </button>
      <div v-if="detailsOpen" id="role-editor-details" class="mt-v2-8">
        <AdminPermissionMatrix v-model="selected" :permissions="ordinary" :can-grant="can" />
        <AdminRoleSensitivePermissions v-model="selected" :permissions="permissions" :can-grant="can" />
      </div>
    </div>

    <AdminRoleMenuPreview :permissions="selected" />
  </div>
</template>
