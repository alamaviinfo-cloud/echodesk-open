<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ClipboardCheck, Plus } from "lucide-vue-next";
import type { HouseholdAssessments } from "~/types/assessments";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";

/**
 * A household's assessments (beneficiary page tab, household dialog): the newest one in short (code, date,
 * interventions, people, open roster decisions), every version, and a way to start a new one. The server sends list
 * rows only (no special field, nothing logged); the full version opens on its own page. Nothing is fetched without the
 * beneficiaries module and an assessments permission.
 */
const props = defineProps<{ householdId: string }>();
const { t } = useI18n();
const fmt = useFormat();
const charity = useCharity();
const modules = useModules();
const assessments = useAssessmentsApi();
const data = ref<HouseholdAssessments | null>(null);
const state = ref<"loading" | "ready" | "error">("loading");
const visible = computed(() => modules.hasModule("beneficiaries")
  && ["assessments.view", "assessments.collect", "assessments.manage"].some((code) => charity.hasPermission(code)));
const canCollect = computed(() => charity.hasPermission("assessments.collect") || charity.hasPermission("assessments.manage"));
const latest = computed(() => data.value?.latest ?? null);

async function load() {
  if (!visible.value || !props.householdId) return;
  state.value = "loading";
  try {
    data.value = await assessments.household(props.householdId);
    state.value = "ready";
  } catch {
    state.value = "error";
  }
}
watch([() => props.householdId, visible], load, { immediate: true });
</script>

<template>
  <UiSection v-if="visible" :title="t('assessments.household.title')" :level="3" data-testid="household-assessments">
    <template #action>
      <UiButton v-if="canCollect" size="sm" variant="outline" @click="navigateTo({ path: '/assessments/new', query: { household: householdId } })">
        <Plus class="size-4" aria-hidden="true" /> {{ t("assessments.household.new") }}
      </UiButton>
    </template>
    <UiSkeletonList v-if="state === 'loading'" :rows="2" />
    <UiErrorState v-else-if="state === 'error'" compact @retry="load" />
    <p v-else-if="!latest" class="flex items-center gap-v2-8 text-sm text-v2-muted"><ClipboardCheck class="size-4" aria-hidden="true" /> {{ t("assessments.household.empty") }}</p>
    <div v-else class="space-y-v2-12">
      <div class="space-y-v2-8 rounded-v2-md border border-v2-border bg-v2-surface p-v2-12">
        <p class="flex flex-wrap items-baseline gap-x-v2-8 text-sm">
          <NuxtLink :to="`/assessments/${latest.id}`" class="font-mono font-semibold underline-offset-2 hover:underline">{{ latest.code }} · v{{ latest.version }}</NuxtLink>
          <span class="text-v2-muted">{{ latest.visit_date ? fmt.date(latest.visit_date) : fmt.date(latest.created_at) }} · {{ latest.round.name }}</span>
        </p>
        <p class="flex flex-wrap gap-x-v2-16 text-sm tabular-nums">
          <span>{{ t("assessments.household.people", { n: latest.member_count }, latest.member_count) }}</span>
          <span v-if="latest.review_count" class="text-v2-waiting">{{ t("assessments.list.reviewCount", { n: latest.review_count }, latest.review_count) }}</span>
          <span v-if="!latest.consent_given" class="text-v2-waiting">{{ t("assessments.list.consentMissing") }}</span>
        </p>
        <ul v-if="latest.interventions.length" class="flex flex-wrap gap-v2-4" :aria-label="t('assessments.fields.interventions')">
          <li v-for="key in latest.interventions" :key="key" class="rounded-full bg-v2-brand-soft px-v2-8 py-0.5 text-xs text-v2-brand-text">{{ t(`assessments.choices.interventions.${key}`) }}</li>
        </ul>
      </div>
      <ol v-if="(data?.versions.length ?? 0) > 1" class="space-y-v2-4 text-sm">
        <li v-for="row in data!.versions" :key="row.id" class="flex flex-wrap gap-x-v2-8">
          <NuxtLink :to="`/assessments/${row.id}`" class="underline-offset-2 hover:underline">v{{ row.version }} · {{ row.code }}</NuxtLink>
          <span class="text-v2-muted">{{ row.visit_date ? fmt.date(row.visit_date) : fmt.date(row.created_at) }}</span>
        </li>
      </ol>
    </div>
  </UiSection>
</template>
