<script setup lang="ts">
import type { PermissionModule } from "~/utils/permissions";
import { levelOf, levelsOf } from "~/utils/roleLevels";

/**
 * A role as a key ring. Each tooth is one module (the editor's simple layer, `utils/roleLevels.ts`): long = manages,
 * middle = custom, short = sees, a dot = no access. Decorative: the card says the same in words.
 */
const props = withDefaults(defineProps<{ modules: PermissionModule[]; permissions: readonly string[]; size?: number }>(), {
  size: 56,
});

const C = 34;
// Teeth stay apart however many modules the catalog has: width follows the gap.
const toothWidth = computed(() => Math.min(3, ((2 * Math.PI * 21) / Math.max(1, props.modules.filter((m) => levelsOf(m).length).length)) * 0.55).toFixed(2));
const teeth = computed(() => {
  const shown = props.modules.filter((module) => levelsOf(module).length);
  const granted = new Set(props.permissions);
  return shown.map((module, i) => {
    const angle = -Math.PI / 2 + (2 * Math.PI * i) / Math.max(1, shown.length);
    const level = levelOf(module, granted);
    const length = level === "manage" ? 11 : level === "custom" ? 8 : level === "view" ? 5.5 : 1.5;
    const at = (r: number) => [C + r * Math.cos(angle), C + r * Math.sin(angle)].map((n) => n.toFixed(1));
    const [x1, y1] = at(21);
    const [x2, y2] = at(21 + length);
    return { key: module.key, x1, y1, x2, y2, level };
  });
});
</script>

<template>
  <svg class="role-key-ring shrink-0" :width="size" :height="size" viewBox="0 0 68 68" aria-hidden="true" data-testid="role-key-ring">
    <circle :cx="C" :cy="C" r="18" fill="none" class="stroke-v2-border-strong" stroke-width="1.6" />
    <line
      v-for="tooth in teeth"
      :key="tooth.key"
      :x1="tooth.x1" :y1="tooth.y1" :x2="tooth.x2" :y2="tooth.y2"
      :stroke-width="toothWidth" stroke-linecap="round"
      :class="tooth.level === 'none' ? 'stroke-v2-border' : tooth.level === 'view' ? 'stroke-v2-brand opacity-50' : 'stroke-v2-brand'"
    />
  </svg>
</template>
