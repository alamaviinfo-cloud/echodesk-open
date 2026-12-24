<script setup lang="ts">
import { computed } from "vue";
import type { NeedFilterSummary } from "~/types/assessments";
import { NEED_KEYS } from "~/utils/assessments/choices";
import { needMatrix } from "~/utils/assessments/needs";

/** Region (or community) × the six needs, each in its own unit; numbers only, right-aligned, tabular. */
const props = defineProps<{ filters: NeedFilterSummary[]; by: "by_region" | "by_community" }>();
const { t } = useI18n();
const fmt = useFormat();
const rows = computed(() => needMatrix(props.filters, props.by));
const unitOf = (key: string) => props.filters.find((f) => f.key === key)?.unit ?? "households";
</script>

<template>
  <UiSection :title="t(`assessments.needs.${by === 'by_region' ? 'byRegion' : 'byCommunity'}`)" :level="3">
    <p v-if="!rows.length" class="text-sm text-v2-muted">{{ t("assessments.needs.noRows") }}</p>
    <!-- A region × needs matrix is desktop work: a note and "show anyway" on phones. -->
    <UiDesktopOnly v-else test-id="assessment-need-table-desktop">
      <div class="min-w-0 overflow-x-auto rounded-v2-md border border-v2-border">
        <table class="w-full min-w-[40rem] text-sm">
          <thead class="bg-v2-subtle text-xs text-v2-muted">
            <tr>
              <th scope="col" class="px-v2-12 py-v2-8 text-start font-medium">{{ t(`assessments.needs.${by === 'by_region' ? 'region' : 'community'}`) }}</th>
              <th v-for="key in NEED_KEYS" :key="key" scope="col" class="px-v2-12 py-v2-8 text-end font-medium">
                {{ t(`assessments.needs.keys.${key}.short`) }}
                <span class="block font-normal">{{ t(`assessments.needs.unitShort.${unitOf(key)}`) }}</span>
              </th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border">
            <tr v-for="row in rows" :key="row.name">
              <th scope="row" class="px-v2-12 py-v2-8 text-start font-medium">{{ row.name || t(`assessments.needs.${by === 'by_region' ? 'noRegion' : 'noCommunity'}`) }}</th>
              <td v-for="key in NEED_KEYS" :key="key" class="whitespace-nowrap px-v2-12 py-v2-8 text-end tabular-nums" :class="{ 'text-v2-muted': !row.counts[key] }">
                {{ fmt.number(row.counts[key]) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </UiDesktopOnly>
  </UiSection>
</template>
