<script setup lang="ts">
import type { Permission } from "~/types";
import { groupPermissions, permissionLabels, type PermissionModule } from "~/utils/permissions";
import { addedByLevel, applyLevel, hasSensitiveOn, levelOf, levelsOf, removedByLevel, type RoleLevel } from "~/utils/roleLevels";

/**
 * The role editor's simple layer: per module no access / sees / manages (`utils/roleLevels.ts`). A module that fits
 * none shows "Custom" and a button that opens the detailed matrix (`custom`). A level that would switch on a
 * permission `canGrant` refuses is disabled (UI guard only, `utils/roleGrantGuard.ts`); a level chosen on a custom
 * module first says what it takes away.
 */
const props = defineProps<{ modelValue: string[]; permissions: Permission[]; canGrant?: (codename: string) => boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: string[]]; custom: [] }>();

const { t, te } = useI18n();
const dialog = useConfirm();
const labels = permissionLabels((k) => t(k), (k) => te(k));
// A module made only of sensitive codenames has no level to pick: it is listed with the sensitive permissions only.
const modules = computed(() => groupPermissions(props.permissions).filter((module) => levelsOf(module).length));
const granted = computed(() => new Set(props.modelValue));

const blocked = (module: PermissionModule, level: RoleLevel) =>
  !!props.canGrant && addedByLevel(props.modelValue, module, level).some((code) => !props.canGrant!(code));
const anyBlocked = computed(() => modules.value.some((module) => levelsOf(module).some((level) => blocked(module, level))));

async function choose(module: PermissionModule, level: RoleLevel) {
  if (blocked(module, level)) return;
  const removed = levelOf(module, granted.value) === "custom" ? removedByLevel(props.modelValue, module, level) : [];
  if (removed.length) {
    const list = removed.map((code) => labels.action(code.slice(module.key.length + 1))).join(", ");
    const message = t("roles.levels.customWarn", { module: labels.module(module.key), list });
    if (!(await dialog.confirm({ message, confirmText: t(`roles.levels.${level}`) }))) return;
  }
  emit("update:modelValue", applyLevel(props.modelValue, module, level));
}
</script>

<template>
  <div>
    <p v-if="anyBlocked" class="mb-v2-8 text-v2-body-sm text-v2-muted" data-testid="role-levels-guard-note">{{ t("roles.guard.notHeld") }}</p>
    <ul class="divide-y divide-v2-border rounded-v2-md border border-v2-border" data-testid="role-module-levels">
      <li v-for="module in modules" :key="module.key" class="flex flex-wrap items-center gap-v2-8 px-v2-12 py-v2-8" :data-testid="`role-level-${module.key}`">
        <span :id="`role-level-label-${module.key}`" class="min-w-0 flex-1 text-v2-body text-v2-text">{{ labels.module(module.key) }}</span>
        <button
          v-if="levelOf(module, granted) === 'custom'"
          type="button"
          class="min-h-11 rounded-v2-sm px-v2-8 text-v2-body-sm text-v2-brand-text underline underline-offset-4"
          :data-testid="`role-level-custom-${module.key}`"
          @click="emit('custom')"
        >
          {{ t("roles.levels.custom") }}
        </button>
        <button
          v-if="hasSensitiveOn(module, granted)"
          type="button"
          class="min-h-11 rounded-v2-sm px-v2-8 text-v2-body-sm text-v2-brand-text underline underline-offset-4"
          :data-testid="`role-level-sensitive-${module.key}`"
          @click="emit('custom')"
        >
          {{ t("roles.levels.plusSensitive") }}
        </button>
        <div role="radiogroup" :aria-labelledby="`role-level-label-${module.key}`" class="inline-flex rounded-v2-sm border border-v2-border">
          <button
            v-for="level in levelsOf(module)"
            :key="level"
            type="button"
            role="radio"
            :aria-checked="levelOf(module, granted) === level"
            :disabled="blocked(module, level)"
            :title="blocked(module, level) ? t('roles.guard.notHeld') : undefined"
            class="min-h-11 px-v2-8 text-v2-body-sm transition-colors duration-150 first:rounded-s-v2-sm last:rounded-e-v2-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
            :class="levelOf(module, granted) === level ? 'bg-v2-brand text-v2-on-brand' : 'bg-v2-surface text-v2-text hover:bg-v2-subtle'"
            :data-testid="`role-level-${module.key}-${level}`"
            @click="choose(module, level)"
          >
            {{ t(`roles.levels.${level}`) }}
          </button>
        </div>
      </li>
    </ul>
  </div>
</template>
