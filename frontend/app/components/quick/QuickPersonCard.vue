<script setup lang="ts">
import { computed } from "vue";
import { ChevronRight, House, Package, Phone } from "lucide-vue-next";
import type { BeneficiaryLookupItem } from "~/types/quick";
import { recentAidDays } from "~/utils/quickAid";

/** A tappable search hit: name, household, last aid — everything needed to pick the right person. */
const props = defineProps<{ person: BeneficiaryLookupItem }>();
const emit = defineEmits<{ select: [person: BeneficiaryLookupItem] }>();

const { t } = useI18n();
const fmt = useFormat();

const details = computed(() =>
  [
    props.person.code,
    props.person.age != null ? t("quick.person.age", props.person.age) : "",
    props.person.gender ? t(`beneficiaries.g_${props.person.gender}`) : "",
  ].filter(Boolean).join(" · "),
);
const household = computed(() => {
  const p = props.person;
  if (!p.household_code) return "";
  const size = p.household_member_count ? t("quick.person.householdSize", p.household_member_count) : "";
  return [p.household_code, p.household_head_name, size].filter(Boolean).join(" · ");
});
const aidDaysAgo = computed(() => recentAidDays(props.person.last_aid_at));
const recentAid = computed(() => aidDaysAgo.value !== null);
const lastAid = computed(() => {
  const p = props.person;
  if (!p.last_aid_at) return t("quick.person.noAid");
  const type = p.last_aid_type ? t(`beneficiaries.aid_${p.last_aid_type}`) : "";
  return t("quick.person.lastAid", { date: fmt.date(p.last_aid_at), type });
});
</script>

<template>
  <button
    type="button"
    class="flex w-full items-center gap-3 rounded-2xl border border-border bg-card p-4 text-left shadow-sm transition-[transform,background-color] duration-150 active:scale-[0.99] active:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    data-testid="quick-person"
    @click="emit('select', person)"
  >
    <span class="min-w-0 flex-1 space-y-1">
      <span class="flex flex-wrap items-center gap-2">
        <span class="text-base font-semibold text-foreground">{{ person.full_name }}</span>
        <span v-if="person.status === 'archived'" class="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
          {{ t("beneficiaries.st_archived") }}
        </span>
      </span>
      <span class="block text-sm text-slate-600">{{ details }}</span>
      <span v-if="household" class="flex items-start gap-1.5 text-sm text-slate-600">
        <House class="mt-0.5 size-4 shrink-0 text-slate-400" aria-hidden="true" />
        <span class="sr-only">{{ t("beneficiaries.household") }}:</span> {{ household }}
      </span>
      <span
        class="flex items-start gap-1.5 text-sm"
        :class="recentAid ? 'font-medium text-amber-800' : 'text-slate-600'"
        data-testid="quick-person-aid"
      >
        <Package class="mt-0.5 size-4 shrink-0" :class="recentAid ? 'text-amber-600' : 'text-slate-400'" aria-hidden="true" />
        <span>
          {{ lastAid }}
          <span v-if="recentAid" class="block text-xs">{{ t("quick.person.recentAid", aidDaysAgo ?? 0) }}</span>
        </span>
      </span>
      <span v-if="person.phone" class="flex items-center gap-1.5 text-sm text-slate-600">
        <Phone class="size-4 shrink-0 text-slate-400" aria-hidden="true" /> {{ person.phone }}
      </span>
      <UiHiddenValue v-else-if="person.sensitive_hidden" :label="t('quick.person.phoneHidden')" />
    </span>
    <ChevronRight class="size-5 shrink-0 text-slate-400" aria-hidden="true" />
  </button>
</template>
