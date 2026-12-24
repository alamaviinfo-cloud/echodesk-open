<script setup lang="ts">
import { AlertTriangle, ArrowRight } from "lucide-vue-next";
import type { BeneficiaryLookupItem } from "~/types/quick";

/** "This person may already be registered": the matches, each with a way to use that record instead. */
defineProps<{
  matches: BeneficiaryLookupItem[];
  /** Offer "Record aid" for the existing record (beneficiaries.distribute). */
  canDistribute: boolean;
}>();
const emit = defineEmits<{ distribute: [person: BeneficiaryLookupItem] }>();
const { t } = useI18n();
</script>

<template>
  <div v-if="matches.length" class="rounded-2xl border border-amber-200 bg-amber-50 p-3" role="status" data-testid="quick-duplicates">
    <p class="flex items-start gap-2 text-sm font-medium text-amber-900">
      <AlertTriangle class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("quick.person.duplicateTitle") }}
    </p>
    <ul class="mt-2 space-y-2">
      <li v-for="person in matches" :key="person.id" class="rounded-xl bg-white/80 p-3">
        <p class="font-semibold text-foreground">{{ person.full_name }}</p>
        <p class="text-sm text-slate-600">{{ [person.code, person.household_code, person.phone].filter(Boolean).join(" · ") }}</p>
        <div class="mt-2 flex flex-wrap gap-2">
          <UiButton
            v-if="canDistribute"
            size="sm"
            class="h-10"
            data-testid="quick-duplicate-distribute"
            @click="emit('distribute', person)"
          >
            {{ t("quick.person.duplicateDistribute") }} <ArrowRight class="size-4" aria-hidden="true" />
          </UiButton>
          <NuxtLink
            :to="`/beneficiaries/${person.id}`"
            class="inline-flex h-10 items-center rounded-lg border border-input bg-background px-3 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {{ t("quick.person.duplicateOpen") }}
          </NuxtLink>
        </div>
      </li>
    </ul>
    <p class="mt-2 text-xs text-amber-900">{{ t("quick.person.duplicateContinue") }}</p>
  </div>
</template>
