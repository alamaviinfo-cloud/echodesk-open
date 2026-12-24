<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { Home, Search, X } from "lucide-vue-next";
import type { BeneficiaryHousehold } from "~/types";
import type { NewHousehold } from "~/types/assessments";
import { householdLabel, type HouseholdChoice } from "~/utils/assessments/form";
import { useFormShellError } from "~/composables/useFormShell";

/**
 * Whose assessment: a household already in the registry (search; needs the registry's view permission and a
 * network) or a new household block. The server matches a new one by head + phone, so a repeat never doubles it.
 */
const props = defineProps<{ modelValue: HouseholdChoice; canSearch: boolean; locked?: boolean; error?: string }>();
const emit = defineEmits<{ "update:modelValue": [value: HouseholdChoice] }>();
const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const root = ref<HTMLElement | null>(null);
// In the form shell its error counts in "N fields to fix" and "Go to the first" reaches it.
useFormShellError(() => root.value, () => props.error);
const query = ref("");
const results = ref<BeneficiaryHousehold[]>([]);
const searching = ref(false);
const failed = ref(false);
let timer: ReturnType<typeof setTimeout> | null = null;
let seq = 0;

const NEW_FIELDS: (keyof NewHousehold)[] = ["head_name", "phone", "community", "district", "city", "country", "address"];
const mode = computed(() => (props.canSearch ? props.modelValue.mode : "new"));

function update(patch: Partial<HouseholdChoice>) {
  emit("update:modelValue", { ...props.modelValue, ...patch });
}

function setNew(key: keyof NewHousehold, value: string) {
  update({ new: { ...props.modelValue.new, [key]: value } });
}

async function search() {
  const id = ++seq;
  searching.value = true;
  failed.value = false;
  try {
    const params = new URLSearchParams({ limit: "10" });
    if (query.value.trim()) params.set("q", query.value.trim());
    const page = await api.get<{ results: BeneficiaryHousehold[] }>(`/charities/${charity.current.value?.id}/households?${params}`);
    if (id === seq) results.value = page.results;
  } catch {
    if (id === seq) failed.value = true;
  } finally {
    if (id === seq) searching.value = false;
  }
}

watch(query, () => {
  if (timer) clearTimeout(timer);
  timer = setTimeout(() => void search(), 300);
});
watch(mode, (now) => now === "existing" && !props.modelValue.id && void search(), { immediate: true });
onBeforeUnmount(() => timer && clearTimeout(timer));

function choose(household: BeneficiaryHousehold) {
  update({ id: household.id, label: householdLabel(household) });
}
</script>

<template>
  <div ref="root" class="space-y-v2-12" data-testid="assessment-household">
    <div v-if="canSearch && !locked" role="radiogroup" :aria-label="t('assessments.form.household')" class="inline-flex rounded-v2-md border border-v2-border bg-v2-surface p-v2-4">
      <button
        v-for="option in (['existing', 'new'] as const)"
        :key="option"
        type="button"
        role="radio"
        :aria-checked="mode === option"
        class="min-h-11 rounded-v2-sm px-v2-12 text-sm font-medium"
        :class="mode === option ? 'bg-v2-brand text-v2-on-brand' : 'text-v2-text hover:bg-v2-subtle'"
        @click="update({ mode: option })"
      >
        {{ t(`assessments.form.householdMode.${option}`) }}
      </button>
    </div>
    <p v-if="error" class="text-xs font-medium text-destructive" role="alert">{{ error }}</p>

    <template v-if="mode === 'existing'">
      <div v-if="modelValue.id" class="flex items-center gap-v2-8 rounded-v2-md border border-v2-border bg-v2-surface px-v2-12 py-v2-8">
        <Home class="size-4 shrink-0 text-v2-muted" aria-hidden="true" />
        <span class="min-w-0 flex-1 truncate text-sm font-medium" data-testid="assessment-household-chosen">{{ modelValue.label || t("assessments.form.householdChosen") }}</span>
        <UiIconButton v-if="!locked" :label="t('assessments.form.householdChange')" @click="update({ id: null, label: '' })"><X class="size-4" /></UiIconButton>
      </div>
      <template v-else>
        <div class="relative">
          <Search class="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-v2-muted" aria-hidden="true" />
          <UiInput v-model="query" type="search" class="ps-9" :placeholder="t('assessments.form.householdSearch')" :aria-label="t('assessments.form.householdSearch')" />
        </div>
        <UiSkeletonList v-if="searching && !results.length" :rows="2" />
        <p v-else-if="failed" class="text-sm text-v2-muted">{{ t("assessments.form.householdSearchFailed") }}</p>
        <p v-else-if="!results.length" class="text-sm text-v2-muted">{{ t("assessments.form.householdNone") }}</p>
        <ul v-else class="divide-y divide-border rounded-v2-md border border-v2-border bg-v2-surface">
          <li v-for="household in results" :key="household.id">
            <button type="button" class="flex min-h-11 w-full items-center gap-v2-8 px-v2-12 py-v2-8 text-start text-sm hover:bg-v2-subtle" @click="choose(household)">
              <span class="font-mono text-xs text-v2-muted">{{ household.code }}</span>
              <span class="min-w-0 flex-1 truncate">{{ household.head_name || "—" }}</span>
              <span class="hidden text-xs text-v2-muted sm:inline">{{ [household.community, household.city].filter(Boolean).join(", ") }}</span>
            </button>
          </li>
        </ul>
      </template>
    </template>

    <div v-else class="grid gap-v2-12 sm:grid-cols-2">
      <UiFormField v-for="key in NEW_FIELDS" :key="key" :label="t(`assessments.household.${key}`)" :required="key === 'head_name'" :class="key === 'address' ? 'sm:col-span-2' : undefined">
        <UiInput :model-value="modelValue.new[key]" :type="key === 'phone' ? 'tel' : 'text'" autocomplete="off" @update:model-value="setNew(key, String($event ?? ''))" />
      </UiFormField>
    </div>
  </div>
</template>
