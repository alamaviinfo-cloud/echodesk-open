<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ClipboardCheck } from "lucide-vue-next";
import type { AssessmentField } from "~/types/assessments";
import FormPage from "~/components/FormPage.vue";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";
import { useHouseholdMembers } from "~/composables/useHouseholdMembers";
import { SECTIONS } from "~/utils/assessments/choices";
import { buildPayload, validateForm, type FormValue } from "~/utils/assessments/form";
import { useAssessmentOfficeForm } from "~/composables/useAssessmentOfficeForm";
import AssessmentHouseholdPicker from "~/components/assessments/AssessmentHouseholdPicker.vue";
import AssessmentRosterEditor from "~/components/assessments/AssessmentRosterEditor.vue";
import AssessmentSectionFields from "~/components/assessments/AssessmentSectionFields.vue";
import AssessmentFormBlocked from "~/components/assessments/AssessmentFormBlocked.vue";

// The office form: a new assessment (`?household=<id>` for a registry household) or a new version of one
// (`?based_on=<id>`, which must be the household's newest version: the server answers 409 otherwise).
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const route = useRoute();
const toast = useToast();
const dialog = useConfirm();
const charity = useCharity();
const assessments = useAssessmentsApi();
const basedOn = typeof route.query.based_on === "string" ? route.query.based_on : "";
const householdParam = typeof route.query.household === "string" ? route.query.household : "";
const thisYear = new Date().getFullYear();

const form = useAssessmentOfficeForm(basedOn, householdParam);
const { state, rounds, errors, status, loadError, latestId, snapshot, load } = form;
const saving = ref(false);
const formPage = ref<InstanceType<typeof FormPage> | null>(null);
const canCollect = computed(() => charity.hasPermission("assessments.collect") || charity.hasPermission("assessments.manage"));
const canSearch = computed(() => charity.hasPermission("beneficiaries.view"));
const registry = useHouseholdMembers(computed(() => (state.household.mode === "existing" ? state.household.id : null)));
const dirty = computed(() => status.value === "ready" && JSON.stringify(state) !== snapshot.value);
const title = computed(() => t(basedOn ? "assessments.form.titleVersion" : "assessments.form.titleNew"));
const roundOptions = computed(() =>
  rounds.value.filter((r) => r.status !== "closed" || r.id === state.round_id).map((r) => ({ value: r.id, label: `${r.code_prefix} · ${r.name}` })),
);

watch(registry.label, (label) => {
  if (label && state.household.mode === "existing" && !state.household.label) state.household.label = label;
});

// The draft on this device is per form: a new assessment (per registry household) or a new version of one.
const draftKey = basedOn ? `assessment-version:${basedOn}` : `assessment-new:${householdParam || "-"}`;
const restoreDraft = (value: unknown) => void Object.assign(state, value as Partial<typeof state>);

// Warn late, reward early (a-cam form): after "Save" an error leaves as soon as its field is right; none is added
// before the next "Save".
watch(() => JSON.stringify(state), () => {
  const shown = Object.keys(errors.value);
  if (!shown.length) return;
  const now = validateForm(state, thisYear);
  if (shown.some((key) => !(key in now))) errors.value = Object.fromEntries(shown.filter((key) => key in now).map((key) => [key, now[key]!]));
});

const setField = (key: AssessmentField, value: FormValue) => void (state.data[key] = value);
const fieldErrors = computed(() => errors.value);

async function onStale() {
  const moved = form.mark();
  const ok = await dialog.confirm({ title: t("assessments.form.staleTitle"), message: t("errors.error.assessments.stale_version"), confirmText: t("assessments.form.openLatest") });
  if (!ok || !state.household.id) return;
  try {
    const found = await assessments.household(state.household.id);
    if (found.latest && !moved()) await formPage.value?.leave(`/assessments/${found.latest.id}`);
  } catch (err) {
    if (!moved()) toast.error(assessments.resolveError(err));
  }
}

async function submit() {
  errors.value = validateForm(state, thisYear);
  if (Object.keys(errors.value).length) return void toast.error(t("assessments.form.fixErrors"));
  saving.value = true;
  const moved = form.mark();
  try {
    const saved = await assessments.create(buildPayload(state));
    // Saved in the charity it was started in: said in one line, never opened in the next one.
    if (moved()) return void toast.success(t("assessments.cam.savedBefore"));
    toast.success(t("assessments.form.saved", { code: saved.code }));
    await formPage.value?.leave(`/assessments/${saved.id}`);
  } catch (err) {
    const detail = (err as { detail?: unknown }).detail;
    if (moved()) toast.error(assessments.resolveError(err));
    else if (detail === "error.assessments.stale_version") await onStale();
    else if (detail === "error.assessments.special_needs_consent") {
      errors.value = { consent_given: "assessments.form.errors.specialNeedsConsent" };
      toast.error(t("assessments.form.fixErrors"));
    } else toast.error(assessments.resolveError(err));
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <div v-if="status !== 'ready'" class="mx-auto w-full max-w-3xl">
    <PageHeader :title="title" :icon="ClipboardCheck" back-to="/assessments" />
    <UiSkeletonList v-if="status === 'loading'" :rows="6" />
    <UiErrorState v-else-if="status === 'error'" :message="loadError" @retry="load" />
    <AssessmentFormBlocked v-else :status="status" :latest-id="latestId" />
  </div>
  <FormPage
    v-else
    ref="formPage"
    :title="title"
    :description="t('assessments.cam.formDescription')"
    :icon="ClipboardCheck"
    back-to="/assessments"
    cancel-to="/assessments"
    :submit-label="t(basedOn ? 'assessments.form.submitVersion' : 'assessments.form.submit')"
    :dirty="dirty"
    :busy="saving"
    :disabled="!canCollect"
    :draft-key="draftKey"
    :draft-value="state"
    @submit="submit"
    @restore-draft="restoreDraft"
  >
    <UiSection id="assessment-section-setup" :title="t('assessments.sections.setup.title')" :description="t('assessments.sections.setup.description')" flush>
      <div class="space-y-v2-16">
        <UiFormField :label="t('assessments.form.round')" required :error="errors.round ? t(errors.round) : undefined">
          <UiSelect v-model="state.round_id" :options="roundOptions" :placeholder="t('assessments.form.choose')" data-testid="assessment-round" />
        </UiFormField>
        <AssessmentHouseholdPicker v-model="state.household" :can-search="canSearch" :locked="!!basedOn" :error="errors.household ? t(errors.household) : undefined" />
      </div>
    </UiSection>
    <UiSection v-for="section in SECTIONS" :id="`assessment-section-${section.key}`" :key="section.key" :title="t(`assessments.sections.${section.key}.title`)" :description="t(`assessments.sections.${section.key}.description`)">
      <AssessmentRosterEditor v-if="section.key === 'members'" v-model="state.members" :existing="registry.members.value" :errors="fieldErrors" :this-year="thisYear" />
      <AssessmentSectionFields v-else :section="section" :data="state.data" :errors="fieldErrors" @set="setField" />
    </UiSection>
  </FormPage>
</template>
