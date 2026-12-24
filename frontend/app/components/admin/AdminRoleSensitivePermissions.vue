<script setup lang="ts">
import type { Permission } from "~/types";
import { actionOf, moduleOf, permissionLabels } from "~/utils/permissions";
import { SENSITIVE_PERMISSIONS } from "~/utils/sensitivePermissions";

/**
 * The permissions the three levels, the matrix and the suggested roles never switch on by themselves
 * (`utils/sensitivePermissions.ts`), granted here one by one. `canGrant` refuses switching on what the editor does not
 * hold (UI guard only, `utils/roleGrantGuard.ts`).
 */
const props = defineProps<{ modelValue: string[]; permissions: Permission[]; canGrant?: (codename: string) => boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: string[]] }>();

const { t, te } = useI18n();
const labels = permissionLabels((k) => t(k), (k) => te(k));
const known = computed(() => new Set(props.permissions.map((p) => p.codename)));
const rows = computed(() => SENSITIVE_PERMISSIONS.filter((code) => known.value.has(code)));
const selected = computed(() => new Set(props.modelValue));
const locked = (code: string) => !selected.value.has(code) && !!props.canGrant && !props.canGrant(code);

function toggle(code: string, on: boolean) {
  if (on && locked(code)) return;
  emit("update:modelValue", on ? [...props.modelValue, code] : props.modelValue.filter((c) => c !== code));
}
</script>

<template>
  <fieldset v-if="rows.length" class="mt-v2-16" data-testid="role-sensitive-permissions">
    <legend class="text-v2-body font-v2-strong text-v2-strong">{{ t("roles.sensitive.title") }}</legend>
    <p class="mb-v2-8 text-v2-body-sm text-v2-muted">{{ t("roles.sensitive.hint") }}</p>
    <ul class="grid grid-cols-1 gap-v2-4 sm:grid-cols-2">
      <li v-for="code in rows" :key="code">
        <label class="flex min-h-11 cursor-pointer items-center gap-v2-8 text-v2-body-sm text-v2-text" :title="locked(code) ? t('roles.guard.notHeld') : code">
          <input
            type="checkbox"
            class="size-4 rounded-v2-sm border-input"
            :checked="selected.has(code)"
            :disabled="locked(code)"
            :data-testid="`sensitive-${code}`"
            @change="toggle(code, ($event.target as HTMLInputElement).checked)"
          />
          {{ labels.module(moduleOf(code)) }} · {{ labels.action(actionOf(code)) }}
        </label>
      </li>
    </ul>
  </fieldset>
</template>
