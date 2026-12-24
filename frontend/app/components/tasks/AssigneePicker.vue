<script setup lang="ts">
import { nextTick, onBeforeUnmount, useId } from "vue";
import { Check, RotateCw, Search, UserPlus, X } from "lucide-vue-next";
import type { TaskAssigneeRef } from "~/types";

type Kind = "member" | "volunteer";
type LoadState = "idle" | "loading" | "error" | "ready";
interface Option {
  id: string;
  name: string;
}

const props = defineProps<{
  charityId: string;
  assignees: TaskAssigneeRef[];
  disabled?: boolean;
}>();

const emit = defineEmits<{
  add: [payload: { type: Kind; id: string }];
  remove: [payload: { type: Kind; id: string }];
}>();

const { t } = useI18n();
const api = useApi();
const charity = useCharity();

/** Volunteers are searched on the server; this many come back per query. */
const VOLUNTEER_LIMIT = 20;
const SEARCH_DEBOUNCE_MS = 300;

const open = ref(false);
const kind = ref<Kind>("member");
const query = ref("");
const activeIndex = ref(0);
const root = ref<HTMLElement | null>(null);
const popover = ref<HTMLElement | null>(null);
const listId = useId();
const optionPrefix = useId();

const canSeeVolunteers = computed(() => charity.hasPermission("volunteers.view"));

const members = ref<Option[]>([]);
const memberState = ref<LoadState>("idle");
const volunteers = ref<Option[]>([]);
const volunteerState = ref<LoadState>("idle");
const volunteerTotal = ref(0);

async function loadMembers() {
  memberState.value = "loading";
  try {
    const list = await api.get<Array<{ id: string; user_name: string }>>(`/charities/${props.charityId}/members`);
    members.value = list.map((m) => ({ id: m.id, name: m.user_name }));
    memberState.value = "ready";
  } catch {
    memberState.value = "error";
  }
}

let volunteerRequest = 0;
async function loadVolunteers() {
  const request = ++volunteerRequest;
  volunteerState.value = "loading";
  const params = new URLSearchParams({ limit: String(VOLUNTEER_LIMIT) });
  const q = query.value.trim();
  if (q) params.set("search", q);
  try {
    const res = await api.get<{ count: number; results: Array<{ id: string; full_name: string }> }>(
      `/charities/${props.charityId}/volunteers?${params}`,
    );
    if (request !== volunteerRequest) return; // a newer search superseded this one
    volunteers.value = res.results.map((v) => ({ id: v.id, name: v.full_name }));
    volunteerTotal.value = res.count;
    volunteerState.value = "ready";
  } catch {
    if (request === volunteerRequest) volunteerState.value = "error";
  }
}

function ensureLoaded() {
  if (kind.value === "member" && memberState.value === "idle") void loadMembers();
  if (kind.value === "volunteer" && volunteerState.value === "idle") void loadVolunteers();
}

function retry() {
  if (kind.value === "member") void loadMembers();
  else void loadVolunteers();
}

let searchTimer: ReturnType<typeof setTimeout> | null = null;
watch(query, () => {
  activeIndex.value = 0;
  if (kind.value !== "volunteer") return;
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(loadVolunteers, SEARCH_DEBOUNCE_MS);
});
watch(kind, (next) => {
  activeIndex.value = 0;
  if (next === "volunteer") void loadVolunteers();
  else ensureLoaded();
});

const loadState = computed(() => (kind.value === "member" ? memberState.value : volunteerState.value));

const options = computed<Option[]>(() => {
  if (kind.value === "volunteer") return volunteers.value;
  const q = query.value.trim().toLocaleLowerCase();
  return q ? members.value.filter((o) => o.name.toLocaleLowerCase().includes(q)) : members.value;
});

const assignedIds = computed(() => ({
  member: new Set(props.assignees.filter((a) => a.type === "member").map((a) => a.membership_id)),
  volunteer: new Set(props.assignees.filter((a) => a.type === "volunteer").map((a) => a.volunteer_id)),
}));

function isAssigned(id: string): boolean {
  return assignedIds.value[kind.value].has(id);
}

function pick(option: Option | undefined) {
  if (!option) return;
  const payload = { type: kind.value, id: option.id };
  if (isAssigned(option.id)) emit("remove", payload);
  else emit("add", payload);
}

const optionId = (index: number) => `${optionPrefix}-${index}`;
const activeDescendant = computed(() => (options.value.length ? optionId(activeIndex.value) : undefined));

function moveActive(delta: number) {
  const count = options.value.length;
  if (!count) return;
  activeIndex.value = (activeIndex.value + delta + count) % count;
  void nextTick(() => document.getElementById(optionId(activeIndex.value))?.scrollIntoView?.({ block: "nearest" }));
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === "ArrowDown") moveActive(1);
  else if (event.key === "ArrowUp") moveActive(-1);
  else if (event.key === "Home") activeIndex.value = 0;
  else if (event.key === "End") activeIndex.value = Math.max(0, options.value.length - 1);
  else if (event.key === "Enter") pick(options.value[activeIndex.value]);
  else return;
  event.preventDefault();
}

function onOutside(event: PointerEvent) {
  if (root.value && !root.value.contains(event.target as Node)) hide();
}

function show() {
  open.value = true;
  ensureLoaded();
  document.addEventListener("pointerdown", onOutside, true);
}

function hide() {
  if (!open.value) return;
  open.value = false;
  query.value = "";
  document.removeEventListener("pointerdown", onOutside, true);
}

// The popover joins the overlay stack: Esc closes it (not the surrounding
// drawer), Tab stays inside, focus returns to the "Assign" button.
useOverlay({ open: () => open.value, panel: popover, onEscape: hide, lockScroll: false });

onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", onOutside, true);
  if (searchTimer) clearTimeout(searchTimer);
});

function initials(name: string): string {
  return name.split(" ").filter(Boolean).map((p) => p[0]).join("").slice(0, 2).toLocaleUpperCase() || "?";
}
</script>

<template>
  <div ref="root" role="group" class="relative">
    <div class="flex flex-wrap items-center gap-2">
      <span
        v-for="a in assignees"
        :key="(a.membership_id ?? a.volunteer_id) ?? a.name"
        data-testid="assignee-chip"
        class="inline-flex items-center gap-1 rounded-full bg-slate-100 py-0.5 pl-1 pr-2 text-xs"
      >
        <span class="grid size-5 place-items-center rounded-full bg-primary-100 text-[11px] font-bold text-primary-700" aria-hidden="true">
          {{ a.initials }}
        </span>
        {{ a.name }}
        <span v-if="a.type === 'volunteer'" class="text-[11px] text-rose-600">
          <span aria-hidden="true">★</span><span class="sr-only">({{ t("tasks.volunteer") }})</span>
        </span>
        <button
          v-if="!disabled"
          type="button"
          data-testid="assignee-remove"
          class="rounded-full text-slate-500 hover:text-rose-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :aria-label="t('common.removeItem', { name: a.name })"
          @click="emit('remove', { type: a.type, id: (a.membership_id ?? a.volunteer_id)! })"
        >
          <X class="size-3" aria-hidden="true" />
        </button>
      </span>
      <span v-if="disabled && !assignees.length" class="text-xs text-slate-500">{{ t("tasks.unassigned") }}</span>

      <button
        v-if="!disabled"
        type="button"
        data-testid="assignee-trigger"
        aria-haspopup="listbox"
        :aria-expanded="open"
        class="inline-flex items-center gap-1 rounded-full border border-dashed border-slate-300 px-2 py-1 text-xs text-slate-600 transition-colors hover:border-primary-400 hover:text-primary-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        @click="open ? hide() : show()"
      >
        <UserPlus class="size-3.5" aria-hidden="true" /> {{ t("tasks.assign") }}
      </button>
    </div>

    <div
      v-if="open"
      ref="popover"
      data-testid="assignee-popover"
      class="absolute left-0 z-50 mt-1 w-72 max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border border-slate-200 bg-white shadow-lg"
    >
      <div v-if="canSeeVolunteers" class="flex border-b border-slate-100" role="group" :aria-label="t('tasks.assigneeKind')">
        <button
          v-for="opt in (['member', 'volunteer'] as const)"
          :key="opt"
          type="button"
          :data-testid="`assignee-kind-${opt}`"
          :aria-pressed="kind === opt"
          class="-mb-px flex-1 border-b-2 py-2 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
          :class="kind === opt ? 'border-primary-600 text-primary-700' : 'border-transparent text-slate-600 hover:text-foreground'"
          @click="kind = opt"
        >
          {{ t(`tasks.assigneeTab.${opt}`) }}
        </button>
      </div>
      <div class="p-2">
        <div class="relative mb-1.5">
          <Search class="absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-slate-500" aria-hidden="true" />
          <input
            v-model="query"
            data-autofocus
            data-testid="assignee-search"
            role="combobox"
            aria-autocomplete="list"
            aria-expanded="true"
            :aria-controls="listId"
            :aria-activedescendant="activeDescendant"
            :aria-label="t('tasks.searchPeople')"
            :placeholder="t('common.search')"
            class="h-9 w-full rounded-md border border-input bg-background pl-8 pr-8 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
            @keydown="onKeydown"
          />
          <UiSpinner v-if="loadState === 'loading' && options.length" class="absolute right-2.5 top-1/2 size-3.5 -translate-y-1/2" />
        </div>

        <div v-if="loadState === 'error'" data-testid="assignee-error" class="flex items-center justify-between gap-2 rounded-lg bg-red-50 px-2.5 py-2 text-xs text-red-700" role="alert">
          {{ t("tasks.peopleLoadFailed") }}
          <button type="button" data-testid="assignee-retry" class="inline-flex items-center gap-1 font-medium underline-offset-2 hover:underline" @click="retry">
            <RotateCw class="size-3" aria-hidden="true" /> {{ t("common.retry") }}
          </button>
        </div>
        <div v-else-if="loadState === 'loading' && !options.length" class="grid place-items-center py-4" data-testid="assignee-loading">
          <UiSpinner />
        </div>

        <ul
          :id="listId"
          role="listbox"
          aria-multiselectable="true"
          :aria-label="t(`tasks.assigneeTab.${kind}`)"
          class="max-h-56 overflow-y-auto"
        >
          <li
            v-for="(o, i) in options"
            :id="optionId(i)"
            :key="o.id"
            role="option"
            data-testid="assignee-option"
            :aria-selected="isAssigned(o.id)"
            class="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-sm transition-colors"
            :class="i === activeIndex ? 'bg-slate-100' : 'hover:bg-slate-50'"
            @mousemove="activeIndex = i"
            @mousedown.prevent
            @click="pick(o)"
          >
            <span class="grid size-6 shrink-0 place-items-center rounded-full bg-primary-100 text-[11px] font-bold text-primary-700" aria-hidden="true">
              {{ initials(o.name) }}
            </span>
            <span class="flex-1 truncate">{{ o.name }}</span>
            <Check v-if="isAssigned(o.id)" class="size-4 shrink-0 text-emerald-600" aria-hidden="true" />
          </li>
        </ul>
        <p v-if="loadState === 'ready' && !options.length" class="py-3 text-center text-xs text-slate-500" data-testid="assignee-empty">
          {{ t("common.noResults") }}
        </p>
        <p v-if="kind === 'volunteer' && loadState === 'ready' && volunteerTotal > volunteers.length" class="px-1 pt-1.5 text-[11px] text-slate-500">
          {{ t("common.showingOf", { shown: volunteers.length, total: volunteerTotal }) }} · {{ t("tasks.refineSearch") }}
        </p>
      </div>
    </div>
  </div>
</template>
