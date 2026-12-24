<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from "vue";
import { Check, House, Search } from "lucide-vue-next";
import type { BeneficiaryHousehold } from "~/types";

export interface QuickHouseholdRef {
  id: string;
  code: string;
  head: string;
}

/** Pick the household a new person joins: search by head name or household code. */
const model = defineModel<QuickHouseholdRef | null>({ required: true });
const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const query = ref("");
const results = ref<BeneficiaryHousehold[]>([]);
const failed = ref(false);
const searched = ref(false);
let timer: ReturnType<typeof setTimeout> | null = null;
let seq = 0;

async function search() {
  const q = query.value.trim();
  const mine = ++seq;
  if (q.length < 2) {
    results.value = [];
    searched.value = false;
    return;
  }
  failed.value = false;
  try {
    const page = await api.get<{ results: BeneficiaryHousehold[] }>(
      `/charities/${charity.current.value?.id}/households?${new URLSearchParams({ q, limit: "8" })}`,
    );
    if (mine === seq) results.value = page.results;
  } catch {
    if (mine === seq) failed.value = true;
  } finally {
    if (mine === seq) searched.value = true;
  }
}

watch(query, () => {
  if (timer) clearTimeout(timer);
  timer = setTimeout(() => void search(), 300);
});
onBeforeUnmount(() => {
  if (timer) clearTimeout(timer);
});

function pick(household: BeneficiaryHousehold) {
  model.value = { id: household.id, code: household.code, head: household.head_name };
}
</script>

<template>
  <div class="space-y-2">
    <label class="relative block">
      <span class="sr-only">{{ t("quick.home.searchLabel") }}</span>
      <Search class="pointer-events-none absolute left-3.5 top-1/2 size-5 -translate-y-1/2 text-slate-400" aria-hidden="true" />
      <input
        v-model="query"
        type="search"
        enterkeyhint="search"
        autocomplete="off"
        class="h-12 w-full rounded-xl border border-input bg-background pl-11 pr-3 text-base shadow-sm placeholder:text-slate-400 focus-visible:border-primary-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-200"
        :placeholder="t('quick.home.searchPlaceholder')"
        data-testid="quick-household-search"
      >
    </label>
    <UiErrorState v-if="failed" compact @retry="search" />
    <p v-else-if="searched && !results.length" class="px-1 text-sm text-slate-600">{{ t("quick.home.notFound") }}</p>
    <ul class="space-y-2" data-testid="quick-household-results">
      <li v-for="household in results" :key="household.id">
        <button
          type="button"
          class="flex min-h-14 w-full items-center gap-3 rounded-xl border px-4 py-2 text-left transition-colors duration-150 active:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :class="model?.id === household.id ? 'border-primary-500 bg-primary-50' : 'border-border bg-card'"
          :aria-pressed="model?.id === household.id"
          @click="pick(household)"
        >
          <House class="size-5 shrink-0 text-slate-400" aria-hidden="true" />
          <span class="min-w-0 flex-1">
            <span class="block font-medium">{{ household.head_name }}</span>
            <span class="block text-sm text-slate-600">
              {{ [household.code, t("quick.person.householdSize", household.member_count), household.city].filter(Boolean).join(" · ") }}
            </span>
          </span>
          <Check v-if="model?.id === household.id" class="size-5 shrink-0 text-primary-600" aria-hidden="true" />
        </button>
      </li>
    </ul>
  </div>
</template>
