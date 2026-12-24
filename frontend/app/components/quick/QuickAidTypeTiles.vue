<script setup lang="ts">
import {
  Backpack, Banknote, Beef, Ellipsis, House, Package, Snowflake, SprayCan, Stethoscope, Tent, Ticket, type LucideIcon,
} from "lucide-vue-next";
import { AID_TYPES, type AidType } from "~/utils/quickAid";

const ICONS: Record<AidType, LucideIcon> = {
  food_parcel: Package, cash: Banknote, winter_kit: Snowflake, hygiene_kit: SprayCan, school_kit: Backpack,
  qurbani: Beef, medical: Stethoscope, voucher: Ticket, rent_support: House, shelter: Tent, other: Ellipsis,
};

/** Big one-tap tiles for the aid type (a radio group). */
const model = defineModel<string>({ required: true });
const { t } = useI18n();
</script>

<template>
  <div class="grid grid-cols-[repeat(auto-fill,minmax(min(6.5rem,100%),1fr))] gap-2" role="radiogroup" :aria-label="t('beneficiaries.aidType')">
    <button
      v-for="type in AID_TYPES"
      :key="type"
      type="button"
      role="radio"
      :aria-checked="model === type"
      class="flex min-h-[4.5rem] flex-col items-center justify-center gap-1.5 rounded-xl border px-2 py-2 text-center text-sm font-medium transition-[transform,background-color,border-color] duration-150 active:scale-[0.97] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      :class="model === type ? 'border-primary-500 bg-primary-50 text-primary-800 ring-1 ring-primary-500' : 'border-border bg-card text-slate-700'"
      :data-testid="`aid-${type}`"
      @click="model = type"
    >
      <component :is="ICONS[type]" class="size-6" :class="model === type ? 'text-primary-600' : 'text-slate-500'" aria-hidden="true" />
      <span class="leading-tight">{{ t(`beneficiaries.aid_${type}`) }}</span>
    </button>
  </div>
</template>
