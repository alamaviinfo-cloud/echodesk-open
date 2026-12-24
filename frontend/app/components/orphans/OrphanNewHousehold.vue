<script setup lang="ts">
import { onBeforeUnmount, ref, useId, watch } from "vue";
import { Home, Search } from "lucide-vue-next";
import type { HouseholdOption } from "~/types/orphans";
import type { NewOrphanDraft } from "~/utils/orphanCreate";
import { useOrphans } from "~/composables/useOrphans";

// Step 1: the household the file belongs to — an existing one (search needs `beneficiaries.view`) or a new one.
defineProps<{ canSearch: boolean }>();
const draft = defineModel<NewOrphanDraft>("draft", { required: true });

const { t } = useI18n();
const api = useApi();
const orphans = useOrphans();
const q = ref("");
// Radios name themselves (head of household; code, place and size as the description), never a value or "on".
const uid = useId();
const results = ref<HouseholdOption[]>([]);
const state = ref<"idle" | "loading" | "ready" | "error">("idle");
const error = ref("");
/** The words of the last answered search: an empty answer to no words is a hint to type, not "not found". */
const searched = ref("");
let timer: ReturnType<typeof setTimeout> | null = null;
let seq = 0;

async function search() {
  const id = ++seq;
  const words = q.value.trim();
  state.value = "loading";
  try {
    const found = await orphans.households(q.value);
    if (id !== seq) return;
    results.value = found;
    searched.value = words;
    state.value = "ready";
  } catch (err) {
    if (id !== seq) return;
    error.value = api.resolveError(err);
    state.value = "error";
  }
}

watch(() => draft.value.householdMode, (mode) => { if (mode === "existing" && state.value === "idle") void search(); }, { immediate: true });
watch(q, () => {
  if (timer) clearTimeout(timer);
  timer = setTimeout(search, 300);
});
onBeforeUnmount(() => timer && clearTimeout(timer));

function pick(household: HouseholdOption) {
  if (draft.value.household?.id !== household.id) {
    draft.value.member = null;
    draft.value.childMode = "new";
    draft.value.duplicatesConfirmed = false;
  }
  draft.value.household = household;
}
</script>

<template>
  <div class="space-y-v2-16" data-testid="orphan-new-household">
    <fieldset v-if="canSearch" class="flex flex-wrap gap-v2-16">
      <legend class="sr-only">{{ t("orphans.new.householdStep") }}</legend>
      <label class="flex min-h-10 items-center gap-v2-8 text-v2-body"><input v-model="draft.householdMode" type="radio" value="existing" :aria-label="t('orphans.new.existingHousehold')" class="size-4" /> {{ t("orphans.new.existingHousehold") }}</label>
      <label class="flex min-h-10 items-center gap-v2-8 text-v2-body"><input v-model="draft.householdMode" type="radio" value="new" :aria-label="t('orphans.new.newHousehold')" class="size-4" data-testid="household-mode-new" /> {{ t("orphans.new.newHousehold") }}</label>
    </fieldset>

    <div v-if="canSearch && draft.householdMode === 'existing'" class="space-y-v2-12">
      <div class="relative">
        <Search class="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-v2-muted" aria-hidden="true" />
        <UiInput v-model="q" type="search" class="ps-9" :placeholder="t('orphans.new.searchHousehold')" :aria-label="t('orphans.new.searchHousehold')" data-testid="household-search" />
      </div>
      <UiSkeletonList v-if="state === 'loading' && !results.length" :rows="3" variant="list" />
      <UiErrorState v-else-if="state === 'error'" compact :message="error" @retry="search" />
      <p v-else-if="state === 'ready' && !results.length" class="text-v2-body-sm text-v2-muted" data-testid="household-empty">
        {{ searched ? t("orphans.new.noHousehold") : t("orphans.new.typeToSearch") }}
      </p>
      <ul v-else class="divide-y divide-v2-border rounded-v2-md border border-v2-border" role="radiogroup" :aria-label="t('orphans.new.existingHousehold')">
        <li v-for="h in results" :key="h.id">
          <label class="flex min-h-11 cursor-pointer items-start gap-v2-12 p-v2-12">
            <input type="radio" name="household" class="mt-1 size-4" :aria-labelledby="`${uid}-${h.id}`" :aria-describedby="`${uid}-${h.id}-facts`" :checked="draft.household?.id === h.id" @change="pick(h)" />
            <span class="min-w-0">
              <span :id="`${uid}-${h.id}`" class="block font-v2-strong text-v2-strong">{{ h.head_name }}</span>
              <span :id="`${uid}-${h.id}-facts`" class="block text-v2-caption text-v2-muted">{{ [h.code, h.community, h.city, h.country].filter(Boolean).join(" · ") }} · {{ t("orphans.new.members", { n: h.member_count }, h.member_count) }}</span>
            </span>
          </label>
        </li>
      </ul>
    </div>

    <div v-else class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
      <p class="flex items-center gap-v2-8 text-v2-body-sm text-v2-muted sm:col-span-2"><Home class="size-4" aria-hidden="true" /> {{ t("orphans.new.newHouseholdHint") }}</p>
      <UiFormField :label="t('orphans.new.headName')" required class="sm:col-span-2">
        <UiInput v-model="draft.newHousehold.head_name" maxlength="255" data-testid="household-head" />
      </UiFormField>
      <UiFormField :label="t('orphans.new.phone')"><UiInput v-model="draft.newHousehold.phone" type="tel" maxlength="50" /></UiFormField>
      <UiFormField :label="t('orphans.fields.community')"><UiInput v-model="draft.newHousehold.community" maxlength="100" /></UiFormField>
      <UiFormField :label="t('orphans.fields.country')"><UiInput v-model="draft.newHousehold.country" maxlength="120" /></UiFormField>
      <UiFormField :label="t('orphans.fields.city')"><UiInput v-model="draft.newHousehold.city" maxlength="120" /></UiFormField>
    </div>
  </div>
</template>
