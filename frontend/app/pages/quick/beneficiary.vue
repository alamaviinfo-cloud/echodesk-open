<script setup lang="ts">
import { computed, nextTick, onMounted } from "vue";
import { HandHeart } from "lucide-vue-next";
import type { BeneficiaryLookupItem } from "~/types/quick";
import { useQuickBeneficiary } from "~/composables/useQuickBeneficiary";
import QuickBeneficiaryFooter from "~/components/quick/QuickBeneficiaryFooter.vue";
import { takeNewPersonSearch } from "~/utils/quickFlowStore";

/** Registering a person on a phone: the essentials → household → consent (+ ID photo) → done. */
definePageMeta({ middleware: ["auth", "quick-flow"] });

const { t } = useI18n();
const route = useRoute();
const router = useRouter();
const charity = useCharity();
const toast = useToast();
const quick = useQuickBeneficiary();
const { flow, state, errors } = quick;
const title = computed(() => t("mobile.quick.beneficiary"));
usePageTitle(title);

/** Opened from the distribution flow: the new person goes straight back there. */
const returnToDistribution = route.query.return === "distribution";
const canDistribute = computed(() => charity.hasPermission("beneficiaries.distribute"));
const canUpload = computed(() => charity.hasPermission("files.upload"));
const headings = computed(() => ({
  person: t("quick.beneficiary.personHeading"),
  home: t("quick.beneficiary.homeHeading"),
  consent: t("quick.beneficiary.consentHeading"),
  done: "",
}));

// The step written out ("2/3 · Household"); the offline line is the footer's.
const stepName = computed(() => t(`quick.cam.steps.${flow.step.value}`));

onMounted(() => {
  if (returnToDistribution) quick.prefill(takeNewPersonSearch(charity.current.value?.id ?? ""));
});

/** Moves to the field the person has to fix (screen readers hear its error). */
function focusFirstError() {
  void nextTick(() => document.querySelector<HTMLElement>('[data-testid="quick-flow"] [aria-invalid="true"]')?.focus());
}

function onNext() {
  const valid = flow.step.value === "person" ? quick.validatePerson() : quick.validateHome();
  if (valid) flow.next();
  else focusFirstError();
}

async function onSave() {
  if (!(await quick.save()) || !state.saved) return focusFirstError();
  if (!returnToDistribution) return flow.goTo("done");
  toast.success(t("quick.beneficiary.saved", { name: state.saved.name }));
  giveAid(state.saved.id);
}

function giveAid(beneficiaryId: string) {
  flow.allowLeave();
  void navigateTo({ path: "/quick/distribution", query: { beneficiary: beneficiaryId } }, { replace: returnToDistribution });
}
function useExisting(person: BeneficiaryLookupItem) {
  giveAid(person.id);
}
function finish() {
  flow.allowLeave();
  if (window.history.state?.back) router.back();
  else void navigateTo("/today");
}
</script>

<template>
  <div class="contents">
    <QuickDone
      v-if="flow.step.value === 'done' && state.saved"
      :title="t('quick.beneficiary.doneTitle')"
      :lines="[state.saved.name, state.saved.code]"
    >
      <UiButton v-if="state.photoFailed" variant="outline" class="mt-4" data-testid="quick-photo-retry" @click="quick.uploadPhoto()">
        {{ t("quick.photo.retry") }}
      </UiButton>
      <template #actions>
        <UiButton v-if="canDistribute" class="h-14 w-full text-base" data-testid="quick-give-aid" @click="giveAid(state.saved.id)">
          <HandHeart class="size-5" aria-hidden="true" /> {{ t("quick.beneficiary.giveAid") }}
        </UiButton>
        <UiButton variant="outline" class="h-14 w-full text-base" data-testid="quick-next-beneficiary" @click="quick.nextPerson()">
          {{ t("quick.beneficiary.another") }}
        </UiButton>
        <UiButton variant="ghost" class="h-12 w-full text-base" data-testid="quick-finish" @click="finish">{{ t("quick.finish") }}</UiButton>
        <NuxtLink :to="`/beneficiaries/${state.saved.id}`" class="mx-auto inline-flex min-h-11 items-center text-sm font-medium text-primary-700 underline-offset-2 hover:underline" @click="flow.allowLeave()">
          {{ t("quick.beneficiary.detailsLater") }}
        </NuxtLink>
      </template>
    </QuickDone>

    <QuickFlowShell
      v-else
      :title="title"
      :heading="headings[flow.step.value]"
      :hint="flow.step.value === 'person' ? t('quick.beneficiary.personHint') : undefined"
      :step="flow.index.value"
      :steps="3"
      :can-back="flow.index.value > 0"
      :exit-to="returnToDistribution ? '/quick/distribution' : '/today'"
      :step-name="stepName"
      @back="flow.back()"
    >
      <template v-if="flow.step.value === 'person'">
        <QuickPersonFields :form="state.person" :first-name-error="errors.firstName" :birth-error="errors.birth">
          <template #after-name>
            <QuickDuplicateNotice :matches="quick.duplicates.matches.value" :can-distribute="canDistribute" @distribute="useExisting" />
          </template>
        </QuickPersonFields>
      </template>

      <template v-else-if="flow.step.value === 'home'">
        <QuickHouseholdFields :form="state.home" :existing-error="errors.existing" />
      </template>

      <template v-else>
        <QuickConsent v-model="state.consent" :error="errors.consent" />
        <div v-if="canUpload" class="space-y-2">
          <p class="text-sm font-medium">{{ t("quick.photo.idLabel") }}</p>
          <p class="text-sm text-slate-600">{{ t("quick.photo.idHint") }}</p>
          <QuickPhotoInput
            v-model="quick.photo.value"
            :camera-label="t('quick.photo.takeId')"
            :file-label="t('quick.photo.pickFile')"
            @too-large="toast.error(t('quick.photo.tooLarge'))"
          />
        </div>
      </template>

      <template #footer>
        <QuickBeneficiaryFooter :step="flow.step.value" :saving="quick.saving.value" @next="onNext" @save="onSave" />
      </template>
    </QuickFlowShell>
  </div>
</template>
