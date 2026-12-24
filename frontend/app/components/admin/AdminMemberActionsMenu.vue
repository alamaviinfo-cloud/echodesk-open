<script setup lang="ts">
import { MoreHorizontal, ShieldCheck, UserCheck, UserMinus, UserX } from "lucide-vue-next";
import type { Membership } from "~/types";

// Per-member admin actions. The page decides what this person may do to this
// member (permissions + hierarchy); the menu only shows what is allowed.
const props = defineProps<{ member: Membership; canAssignRoles: boolean; canManage: boolean; canRemove: boolean }>();
const emit = defineEmits<{ roles: []; suspend: []; reactivate: []; remove: [] }>();

const { t } = useI18n();
const hasActions = computed(() => props.canAssignRoles || props.canManage || props.canRemove);
</script>

<template>
  <!-- Teleported: the member cards clip their overflow, which cut the menu off at the card's edge. -->
  <UiDropdown v-if="hasActions" align="right" width-class="w-56" teleport>
    <template #trigger="{ toggle, attrs }">
      <UiIconButton size="sm" :label="t('members.actionsFor', { name: member.user_name })" v-bind="attrs" data-testid="member-actions" @click="toggle">
        <MoreHorizontal class="size-4" />
      </UiIconButton>
    </template>
    <UiDropdownItem v-if="canAssignRoles" :icon="ShieldCheck" data-testid="member-action-roles" @select="emit('roles')">
      {{ t("members.editRoles") }}
    </UiDropdownItem>
    <UiDropdownItem v-if="canManage && member.status !== 'suspended'" :icon="UserX" data-testid="member-action-suspend" @select="emit('suspend')">
      {{ t("members.suspend") }}
    </UiDropdownItem>
    <UiDropdownItem v-if="canManage && member.status === 'suspended'" :icon="UserCheck" data-testid="member-action-reactivate" @select="emit('reactivate')">
      {{ t("members.reactivate") }}
    </UiDropdownItem>
    <UiDropdownItem v-if="canRemove" :icon="UserMinus" danger data-testid="member-action-remove" @select="emit('remove')">
      {{ t("members.remove") }}
    </UiDropdownItem>
  </UiDropdown>
</template>
