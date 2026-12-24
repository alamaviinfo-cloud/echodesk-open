<script setup lang="ts">
import { computed } from "vue";
import { House, HousePlus, UserRound } from "lucide-vue-next";
import type { QuickChoiceOption } from "./QuickChoice.vue";
import type { QuickHouseholdRef } from "./QuickHouseholdSearch.vue";

/** Where a new beneficiary lives: no household yet, a new one they head, or an existing one. */
export interface QuickHomeDraft {
  mode: "none" | "new" | "existing";
  address: string;
  district: string;
  city: string;
  size: number;
  existing: QuickHouseholdRef | null;
}

defineProps<{ form: QuickHomeDraft; existingError?: string }>();
const { t } = useI18n();

const modes = computed<QuickChoiceOption[]>(() => [
  { value: "none", label: t("quick.home.none"), hint: t("quick.home.noneHint"), icon: UserRound },
  { value: "new", label: t("quick.home.new"), hint: t("quick.home.newHint"), icon: HousePlus },
  { value: "existing", label: t("quick.home.existing"), hint: t("quick.home.existingHint"), icon: House },
]);
</script>

<template>
  <div class="space-y-4">
    <QuickChoice v-model="form.mode" :options="modes" :label="t('quick.home.label')" stacked />

    <div v-if="form.mode === 'new'" class="space-y-3 rounded-2xl border border-border bg-card p-4" data-testid="quick-home-new">
      <UiFormField :label="t('quick.home.address')">
        <UiTextarea v-model="form.address" :rows="2" autocomplete="off" data-testid="quick-home-address" />
      </UiFormField>
      <div class="grid grid-cols-1 gap-3 min-[400px]:grid-cols-2">
        <UiFormField :label="t('quick.home.district')">
          <UiInput v-model="form.district" class="h-12 text-base" autocomplete="off" autocapitalize="words" />
        </UiFormField>
        <UiFormField :label="t('quick.home.city')">
          <UiInput v-model="form.city" class="h-12 text-base" autocomplete="off" autocapitalize="words" />
        </UiFormField>
      </div>
      <QuickStepper v-model="form.size" :label="t('quick.home.size')" :min="1" :max="40" />
    </div>

    <div v-else-if="form.mode === 'existing'" class="space-y-2" data-testid="quick-home-existing">
      <QuickHouseholdSearch v-model="form.existing" />
      <p v-if="existingError" class="text-sm font-medium text-destructive" role="alert">{{ existingError }}</p>
    </div>
  </div>
</template>
