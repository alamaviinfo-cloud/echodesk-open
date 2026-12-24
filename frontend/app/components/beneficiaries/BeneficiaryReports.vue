<script setup lang="ts">
import { HandHeart, Home, Package, Users } from "lucide-vue-next";
import type { ReachReport } from "~/types";

const props = defineProps<{ charityId: string }>();

const { t } = useI18n();
const fmt = useFormat();
const api = useApi();
const toast = useToast();

const report = ref<ReachReport | null>(null);
const loading = ref(true);

async function refresh() {
  loading.value = true;
  try {
    report.value = await api.get<ReachReport>(`/charities/${props.charityId}/beneficiary-reach-report`);
  } catch (e) {
    toast.error(api.resolveError(e));
  } finally {
    loading.value = false;
  }
}
watch(() => props.charityId, refresh, { immediate: true });

const charity = useCharity();

/**
 * The total value per currency, stacked: values recorded without a currency were entered in the organization's own
 * currency (the form asks for it), so they join that line.
 */
const valueLines = computed(() => {
  const base = charity.current.value?.base_currency_code || "";
  const totals = new Map<string, number>();
  for (const row of report.value?.value_by_currency ?? []) {
    const code = row.currency_code || base;
    totals.set(code, (totals.get(code) ?? 0) + row.total);
  }
  if (!totals.size) return [base ? fmt.money(0, base, 0) : fmt.number(0)];
  return [...totals].map(([code, total]) => (code ? fmt.money(total, code, 0) : fmt.number(total)));
});

// Normalised bar rows for a {label: count} map, sorted desc.
function bars(map: Record<string, number>, labeller: (k: string) => string) {
  const rows = Object.entries(map).map(([k, n]) => ({ key: k, label: labeller(k), n }));
  rows.sort((a, b) => b.n - a.n);
  const max = Math.max(1, ...rows.map((r) => r.n));
  return rows.map((r) => ({ ...r, pct: Math.round((r.n / max) * 100) }));
}

const aidBars = computed(() =>
  !report.value ? [] : bars(
    Object.fromEntries(report.value.by_aid_type.map((a) => [a.aid_type, a.count])),
    (k) => t(`beneficiaries.aid_${k}`),
  ),
);
const communityBars = computed(() => (report.value ? bars(report.value.by_community, (k) => k) : []));
const vulnBars = computed(() =>
  report.value ? bars(report.value.by_vulnerability, (k) => t(`beneficiaries.vuln_${k}`)) : [],
);

const hasData = computed(() => report.value && (report.value.total_distributions > 0 || report.value.individuals > 0));
</script>

<template>
  <div>
    <UiSkeletonList v-if="loading" variant="cards" :rows="3" />

    <div v-else-if="report && hasData" class="space-y-5">
      <!-- KPI cards -->
      <div class="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <UiCard class="p-4">
          <div class="flex items-center gap-2 text-primary-600 mb-1"><Users class="size-4" /><span class="text-xs font-medium text-muted-foreground">{{ t("beneficiaries.reportsReached") }}</span></div>
          <p class="text-2xl font-bold tabular-nums">{{ report.unique_individuals_reached }}</p>
          <p class="text-[11px] text-muted-foreground">{{ t("beneficiaries.reportsOfRegistered", { total: report.individuals }) }}</p>
        </UiCard>
        <UiCard class="p-4">
          <div class="flex items-center gap-2 text-emerald-600 mb-1"><Home class="size-4" /><span class="text-xs font-medium text-muted-foreground">{{ t("beneficiaries.reportsHouseholdsReached") }}</span></div>
          <p class="text-2xl font-bold tabular-nums">{{ report.unique_households_reached }}</p>
          <p class="text-[11px] text-muted-foreground">{{ t("beneficiaries.reportsOfRegistered", { total: report.households }) }}</p>
        </UiCard>
        <UiCard class="p-4">
          <div class="flex items-center gap-2 text-violet-600 mb-1"><Package class="size-4" /><span class="text-xs font-medium text-muted-foreground">{{ t("beneficiaries.reportsDistributions") }}</span></div>
          <p class="text-2xl font-bold tabular-nums">{{ report.total_distributions }}</p>
        </UiCard>
        <UiCard class="p-4">
          <div class="flex items-center gap-2 text-amber-600 mb-1"><HandHeart class="size-4" /><span class="text-xs font-medium text-muted-foreground">{{ t("beneficiaries.reportsValue") }}</span></div>
          <p v-for="line in valueLines" :key="line" class="text-2xl font-bold tabular-nums" data-testid="reach-value">{{ line }}</p>
        </UiCard>
      </div>

      <!-- Breakdowns -->
      <div class="grid gap-4 lg:grid-cols-3">
        <UiCard class="p-5">
          <h3 class="text-sm font-semibold mb-3">{{ t("beneficiaries.reportsByAidType") }}</h3>
          <div v-if="aidBars.length" class="space-y-2.5">
            <div v-for="r in aidBars" :key="r.key">
              <div class="flex justify-between text-xs mb-1"><span>{{ r.label }}</span><span class="tabular-nums text-muted-foreground">{{ r.n }}</span></div>
              <div class="h-2 rounded-full bg-slate-100"><div class="h-2 rounded-full bg-primary-500" :style="{ width: r.pct + '%' }" /></div>
            </div>
          </div>
          <p v-else class="text-xs text-muted-foreground">{{ t("beneficiaries.reportsNoBreakdown") }}</p>
        </UiCard>

        <UiCard class="p-5">
          <h3 class="text-sm font-semibold mb-3">{{ t("beneficiaries.reportsByCommunity") }}</h3>
          <div v-if="communityBars.length" class="space-y-2.5">
            <div v-for="r in communityBars" :key="r.key">
              <div class="flex justify-between text-xs mb-1"><span>{{ r.label }}</span><span class="tabular-nums text-muted-foreground">{{ r.n }}</span></div>
              <div class="h-2 rounded-full bg-slate-100"><div class="h-2 rounded-full bg-emerald-500" :style="{ width: r.pct + '%' }" /></div>
            </div>
          </div>
          <p v-else class="text-xs text-muted-foreground">{{ t("beneficiaries.reportsNoBreakdown") }}</p>
        </UiCard>

        <UiCard class="p-5">
          <h3 class="text-sm font-semibold mb-3">{{ t("beneficiaries.reportsByVulnerability") }}</h3>
          <div v-if="vulnBars.length" class="space-y-2.5">
            <div v-for="r in vulnBars" :key="r.key">
              <div class="flex justify-between text-xs mb-1"><span>{{ r.label }}</span><span class="tabular-nums text-muted-foreground">{{ r.n }}</span></div>
              <div class="h-2 rounded-full bg-slate-100"><div class="h-2 rounded-full bg-violet-500" :style="{ width: r.pct + '%' }" /></div>
            </div>
          </div>
          <p v-else class="text-xs text-muted-foreground">{{ t("beneficiaries.reportsNoBreakdown") }}</p>
        </UiCard>
      </div>
    </div>

    <UiCard v-else class="p-10 text-center text-muted-foreground">
      <Package class="size-6 mx-auto mb-2 opacity-40" />
      {{ t("beneficiaries.reportsEmpty") }}
    </UiCard>
  </div>
</template>
