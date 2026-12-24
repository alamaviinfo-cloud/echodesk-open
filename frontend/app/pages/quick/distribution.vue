<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { ArrowRight } from "lucide-vue-next";
import { useQuickDistribution } from "~/composables/useQuickDistribution";
import { usePageRefresh } from "~/composables/usePageRefresh";
import CamOfflineNote from "~/components/CamOfflineNote.vue";
import { handNewPersonSearch } from "~/utils/quickFlowStore";

/** Handing out aid on a phone: find the person → what is given → signature → done. */
definePageMeta({ middleware: ["auth", "quick-flow"] });

const { t } = useI18n();
const route = useRoute();
const router = useRouter();
const quick = useQuickDistribution();
const { flow, state, saver } = quick;
const title = computed(() => t("mobile.quick.distribution"));
usePageTitle(title);

const headings = computed(() => ({
  person: t("quick.distribution.personHeading"),
  aid: t("quick.distribution.aidHeading", { name: state.person?.full_name ?? "" }),
  sign: t("quick.sign.title"),
  done: "",
}));
// The step written out, a calm carried line, and with no connection a line before the
// signature (the hand-over cannot be recorded offline; the signature sheet itself is unchanged).
const stepName = computed(() => t(`quick.cam.steps.${flow.step.value}`));
// Tenant: another organization's search starts empty (mounted again after its permissions are set).
const charity = useCharity();
const charityId = computed(() => charity.current.value?.id);
const searchRef = ref<{ refresh: () => Promise<void> } | null>(null);
// Pull-to-refresh re-runs the search instead of remounting (and losing) the flow.
usePageRefresh(() => searchRef.value?.refresh());

onMounted(() => {
  const preselected = route.query.beneficiary;
  if (typeof preselected === "string" && preselected) {
    void router.replace({ query: {} });
    void quick.preselect(preselected);
  }
});

function registerNew() {
  flow.allowLeave(false);
  handNewPersonSearch(charityId.value ?? "", state.query.trim());
  void navigateTo({ path: "/quick/beneficiary", query: { return: "distribution" } });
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
      v-if="flow.step.value === 'done'"
      :title="t('quick.distribution.doneTitle')"
      :lines="[state.person?.full_name ?? '', quick.aidSummary.value]"
    >
      <template #actions>
        <UiButton class="h-14 w-full text-base" data-testid="quick-next-person" @click="quick.nextPerson()">
          {{ t("quick.distribution.nextPerson") }} <ArrowRight class="size-5" aria-hidden="true" />
        </UiButton>
        <UiButton variant="outline" class="h-14 w-full text-base" data-testid="quick-finish" @click="finish">
          {{ t("quick.finish") }}
        </UiButton>
        <UiButton v-if="quick.canUndo.value" variant="ghost" class="h-12 w-full" data-testid="quick-distribution-undo" @click="quick.undo()">
          {{ t("quick.distribution.undo") }}
        </UiButton>
      </template>
    </QuickDone>

    <QuickFlowShell
      v-else
      :title="title"
      :heading="headings[flow.step.value]"
      :hint="flow.step.value === 'person' ? t('quick.distribution.personHint') : undefined"
      :step="flow.index.value"
      :steps="3"
      :can-back="flow.index.value > 0"
      exit-to="/today"
      :step-name="stepName"
      @back="flow.back()"
    >
      <p
        v-if="flow.step.value === 'person' && quick.carriedSummary.value"
        class="rounded-v2-md bg-v2-subtle px-3 py-2 text-v2-body-sm text-v2-muted"
        data-testid="quick-carried"
      >
        {{ t("quick.distribution.carried", { what: quick.carriedSummary.value }) }}
      </p>
      <QuickPersonSearch
        v-if="flow.step.value === 'person'"
        :key="charityId"
        ref="searchRef"
        v-model:query="state.query"
        @select="quick.selectPerson"
        @create="registerNew"
      />

      <template v-else>
        <QuickChosenPerson v-if="state.person" :person="state.person" @change="flow.goTo('person')" />
        <QuickAidForm :form="state.aid" :currency-code="quick.currencyCode.value" />
      </template>

      <!-- Only on the aid step: under the signature sheet nothing of the page may show through. -->
      <template v-if="flow.step.value === 'aid'" #footer>
        <CamOfflineNote class="mb-v2-8" :text="t('quick.cam.offlineSign')" />
        <UiButton class="h-14 w-full text-base" data-testid="quick-to-signature" @click="flow.goTo('sign')">
          {{ t("quick.distribution.toSignature") }} <ArrowRight class="size-5" aria-hidden="true" />
        </UiButton>
      </template>
    </QuickFlowShell>

    <QuickSignatureSheet
      v-model:id-verified="state.idVerified"
      :open="flow.step.value === 'sign'"
      :person-name="state.person?.full_name ?? ''"
      :summary="quick.aidSummary.value"
      :saving="saver.saving.value"
      :error="saver.signatureError.value"
      :retry-only="!!state.createdId"
      @change="saver.signatureError.value = ''"
      @back="quick.leaveSignature()"
      @save="quick.save"
    />
  </div>
</template>
