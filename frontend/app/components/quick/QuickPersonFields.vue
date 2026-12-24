<script setup lang="ts">
import { computed } from "vue";
import type { QuickChoiceOption } from "./QuickChoice.vue";

/** The essentials of a new beneficiary, as typed in the field. */
export interface QuickPersonDraft {
  firstName: string;
  lastName: string;
  phone: string;
  /** "1985" when only the year is known. */
  birthYear: string;
  /** ISO date when the exact birthday is known. */
  birthDate: string;
  exactDate: boolean;
  gender: string;
}

const props = defineProps<{ form: QuickPersonDraft; firstNameError?: string; birthError?: string }>();
const { t } = useI18n();

const genders = computed<QuickChoiceOption[]>(() =>
  ["female", "male", "other"].map((value) => ({ value, label: t(`beneficiaries.g_${value}`) })),
);

function toggleExact() {
  props.form.exactDate = !props.form.exactDate;
}
</script>

<template>
  <div class="space-y-4">
    <UiFormField :label="t('quick.person.firstName')" required :error="firstNameError">
      <UiInput
        v-model="form.firstName"
        class="h-12 text-base"
        autocomplete="off"
        autocapitalize="words"
        enterkeyhint="next"
        data-testid="quick-first-name"
      />
    </UiFormField>
    <UiFormField :label="t('quick.person.lastName')">
      <UiInput v-model="form.lastName" class="h-12 text-base" autocomplete="off" autocapitalize="words" enterkeyhint="next" data-testid="quick-last-name" />
    </UiFormField>
    <!-- Right under the name, where the person is looking: "already registered?" -->
    <slot name="after-name" />
    <UiFormField :label="t('quick.person.phone')" :hint="t('quick.person.phoneHint')">
      <UiInput
        v-model="form.phone"
        type="tel"
        inputmode="tel"
        class="h-12 text-base"
        autocomplete="off"
        enterkeyhint="next"
        :placeholder="t('quick.person.phonePlaceholder')"
        data-testid="quick-phone"
      />
    </UiFormField>

    <div>
      <UiFormField v-if="!form.exactDate" :label="t('quick.person.birthYear')" :error="birthError" :hint="t('quick.person.birthYearHint')">
        <UiInput
          v-model="form.birthYear"
          inputmode="numeric"
          pattern="[0-9]*"
          maxlength="4"
          class="h-12 text-base"
          autocomplete="off"
          enterkeyhint="done"
          :placeholder="t('quick.person.birthYearPlaceholder')"
          data-testid="quick-birth-year"
        />
      </UiFormField>
      <UiFormField v-else :label="t('quick.person.birthDate')" :error="birthError">
        <UiInput v-model="form.birthDate" type="date" class="h-12 text-base" data-testid="quick-birth-date" />
      </UiFormField>
      <button
        type="button"
        class="mt-1 inline-flex min-h-11 items-center text-sm font-medium text-primary-700 underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        data-testid="quick-birth-toggle"
        @click="toggleExact"
      >
        {{ form.exactDate ? t("quick.person.onlyYear") : t("quick.person.exactDate") }}
      </button>
    </div>

    <div>
      <p class="mb-1.5 text-sm font-medium">{{ t("beneficiaries.gender") }}</p>
      <QuickChoice v-model="form.gender" :options="genders" :label="t('beneficiaries.gender')" />
    </div>
  </div>
</template>
