<script setup lang="ts">
import type { TaskAssigneeRef } from "~/types";

const props = withDefaults(
  defineProps<{ assignees: TaskAssigneeRef[]; max?: number; size?: "sm" | "md" }>(),
  { max: 4, size: "sm" },
);

const shown = computed(() => props.assignees.slice(0, props.max));
const extra = computed(() => Math.max(0, props.assignees.length - props.max));

const { t } = useI18n();
const sizeClass = computed(() => (props.size === "md" ? "size-7 text-[11px]" : "size-6 text-[11px]"));
// Overlap stays small enough that two-letter initials aren't covered by the next avatar.
const overlapClass = computed(() => (props.size === "md" ? "-space-x-1" : "-space-x-0.5"));

function personLabel(a: TaskAssigneeRef): string {
  return a.type === "volunteer" ? t("tasks.assigneeVolunteer", { name: a.name }) : a.name;
}

// Stable per-name color so the same person keeps the same avatar tint.
const TINTS = [
  "bg-blue-100 text-blue-700",
  "bg-emerald-100 text-emerald-700",
  "bg-amber-100 text-amber-700",
  "bg-rose-100 text-rose-700",
  "bg-violet-100 text-violet-700",
  "bg-cyan-100 text-cyan-700",
  "bg-orange-100 text-orange-700",
  "bg-teal-100 text-teal-700",
];
function tint(name: string): string {
  let h = 0;
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) >>> 0;
  return TINTS[h % TINTS.length]!;
}
</script>

<template>
  <div
    v-if="assignees.length"
    role="img"
    :aria-label="t('tasks.assigneesList', { names: assignees.map(personLabel).join(', ') })"
    class="flex items-center"
    :class="overlapClass"
  >
    <template v-for="a in shown" :key="(a.membership_id ?? a.volunteer_id) ?? a.name">
      <img
        v-if="a.avatar_url"
        :src="a.avatar_url"
        alt=""
        :title="personLabel(a)"
        class="shrink-0 rounded-full object-cover ring-2 ring-white"
        :class="sizeClass"
      />
      <span
        v-else
        :title="personLabel(a)"
        class="relative grid shrink-0 place-items-center rounded-full font-bold ring-2 ring-white"
        :class="[sizeClass, tint(a.name)]"
      >
        {{ a.initials }}
        <!-- Above the next avatar in the stack, which would otherwise cover it. -->
        <span v-if="a.type === 'volunteer'" class="absolute -bottom-0.5 -right-0.5 z-[1] size-2 rounded-full bg-rose-500 ring-1 ring-white" />
      </span>
    </template>
    <span
      v-if="extra"
      class="grid shrink-0 place-items-center rounded-full bg-slate-100 font-semibold text-slate-600 ring-2 ring-white"
      :class="sizeClass"
    >
      +{{ extra }}
    </span>
  </div>
</template>
