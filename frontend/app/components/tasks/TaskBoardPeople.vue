<script setup lang="ts">
import { useId } from "vue";
import { ChevronDown, Users } from "lucide-vue-next";
import type { TaskBoardPerson } from "~/types";

// Members and volunteers with tasks on this board, collapsed to an avatar stack.
defineProps<{ people: TaskBoardPerson[] }>();

const { t } = useI18n();
const expanded = ref(false);
const regionId = useId();
const keyOf = (p: TaskBoardPerson) => p.membership_id ?? p.volunteer_id ?? p.name;
</script>

<template>
  <div class="mb-4 rounded-xl border border-slate-200 bg-white px-4 py-2.5">
    <button
      type="button"
      class="flex w-full items-center gap-2 rounded-md text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      :aria-expanded="expanded"
      :aria-controls="regionId"
      @click="expanded = !expanded"
    >
      <Users class="size-4 text-slate-500" aria-hidden="true" />
      <span class="text-sm font-medium">{{ t("tasks.peopleOnBoard") }}</span>
      <span class="text-xs text-slate-500">({{ people.length }})</span>
      <!-- Overlap stays small enough that two-letter initials are never covered by the next avatar. -->
      <span v-if="!expanded" class="ml-1 flex items-center -space-x-1" aria-hidden="true">
        <span
          v-for="p in people.slice(0, 6)"
          :key="keyOf(p)"
          class="grid size-7 shrink-0 place-items-center overflow-hidden rounded-full bg-primary-100 text-[11px] font-bold text-primary-700 ring-2 ring-white"
          :title="p.name"
        >
          <img v-if="p.avatar_url" :src="p.avatar_url" alt="" class="size-7 object-cover" />
          <span v-else>{{ p.initials }}</span>
        </span>
        <span v-if="people.length > 6" class="grid size-7 shrink-0 place-items-center rounded-full bg-slate-100 text-[11px] font-semibold text-slate-600 ring-2 ring-white">
          +{{ people.length - 6 }}
        </span>
      </span>
      <ChevronDown class="ml-auto size-4 text-slate-500 transition-transform duration-200" :class="expanded ? '' : '-rotate-90'" aria-hidden="true" />
    </button>
    <ul v-if="expanded" :id="regionId" class="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
      <li v-for="p in people" :key="keyOf(p)" class="flex items-center gap-2.5 rounded-lg bg-slate-50 px-3 py-2">
        <span class="grid size-8 shrink-0 place-items-center overflow-hidden rounded-full bg-primary-100 text-[11px] font-bold text-primary-700" aria-hidden="true">
          <img v-if="p.avatar_url" :src="p.avatar_url" alt="" class="size-8 object-cover" />
          <span v-else>{{ p.initials }}</span>
        </span>
        <div class="min-w-0">
          <p class="truncate text-sm font-medium">
            {{ p.name }}
            <span v-if="p.kind === 'volunteer'" class="text-[11px] font-normal text-rose-600">· {{ t("tasks.volunteer") }}</span>
          </p>
          <p class="text-[11px] text-slate-600">{{ t("tasks.peopleCounts", { open: p.open_count, done: p.completed_count }) }}</p>
        </div>
      </li>
    </ul>
  </div>
</template>
