<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Download, FlaskConical, RotateCcw, Upload } from "lucide-vue-next";
import type { AssessmentRound } from "~/types/assessments";
import { useAssessmentImport } from "~/composables/useAssessmentImport";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";
import { IMPORT_ACCEPT, IMPORT_MAX_MB } from "~/utils/volunteerImport";
import AssessmentImportHistory from "~/components/assessments/AssessmentImportHistory.vue";
import AssessmentImportHouseholds from "~/components/assessments/AssessmentImportHouseholds.vue";
import AssessmentImportMapping from "~/components/assessments/AssessmentImportMapping.vue";
import PhotoImportEntry from "~/components/photoImport/PhotoImportEntry.vue";

/**
 * "Import" (managers): one row per person, rows with the same "Household no" are one household. Template → file +
 * round → preview and mapping → dry run (exactly what would happen) → import; past imports can be rolled back.
 */
const props = defineProps<{ rounds: AssessmentRound[] }>();
const emit = defineEmits<{ imported: [] }>();
const { t } = useI18n();
const toast = useToast();
const assessments = useAssessmentsApi();
const flow = useAssessmentImport();
const { step, preview, mapping, trial, result, busy } = flow;
const history = ref<InstanceType<typeof AssessmentImportHistory> | null>(null);
const pickError = ref("");
const roundOptions = computed(() => props.rounds.map((r) => ({ value: r.id, label: `${r.code_prefix} · ${r.name}` })));
const canTry = computed(() => !!flow.roundId.value && !flow.missingRef.value && !busy.value);
const toImport = computed(() => (trial.value?.summary.created ?? 0));

watch(step, (now) => {
  if (now === "done") {
    history.value?.reload();
    emit("imported");
  }
});

async function template() {
  try {
    await assessments.downloadTemplate();
  } catch (err) {
    toast.error(assessments.resolveError(err));
  }
}

function onPickError(code: string) {
  pickError.value = t(code === "file_too_large" ? "assessments.import.tooLarge" : "assessments.import.wrongType", { n: IMPORT_MAX_MB });
}
</script>

<template>
  <div class="space-y-v2-24" data-testid="assessment-import">
    <UiSection :title="t('assessments.import.title')" :description="t('assessments.import.intro')">
      <template #action>
        <div class="flex flex-wrap gap-v2-8">
          <PhotoImportEntry mode="form" />
          <UiButton size="sm" variant="outline" data-testid="import-template" @click="template"><Download class="size-4" aria-hidden="true" /> {{ t("assessments.import.template") }}</UiButton>
        </div>
      </template>
      <div class="space-y-v2-16">
        <div class="grid gap-v2-12 sm:grid-cols-2">
          <UiFormField :label="t('assessments.import.round')" required :hint="t('assessments.import.roundHint')">
            <UiSelect v-model="flow.roundId.value" :options="roundOptions" :placeholder="t('assessments.form.choose')" :disabled="step === 'done'" />
          </UiFormField>
          <UiFormField :label="t('assessments.import.file')">
            <UiFileUpload
              :model-value="flow.file.value"
              :accept="IMPORT_ACCEPT"
              :max-size-mb="IMPORT_MAX_MB"
              :disabled="busy || !flow.roundId.value || step === 'done'"
              :placeholder="t('assessments.import.filePlaceholder')"
              @update:model-value="pickError = ''; flow.choose($event)"
              @error="onPickError"
            />
          </UiFormField>
        </div>
        <p class="text-xs text-v2-muted">{{ t("assessments.import.privacy") }}</p>
        <p v-if="pickError || flow.error.value" class="rounded-v2-md bg-danger-surface px-v2-12 py-v2-8 text-sm text-danger" role="alert">{{ pickError || flow.error.value }}</p>
        <p v-if="busy" class="flex items-center gap-v2-8 text-sm text-v2-muted" aria-live="polite"><UiSpinner class="size-4" /> {{ t("assessments.import.working") }}</p>
      </div>
    </UiSection>

    <template v-if="preview && step !== 'done'">
      <AssessmentImportMapping v-model="mapping" :columns="preview.columns" :fields="preview.fields" />
      <p v-if="flow.missingRef.value" class="rounded-v2-md border border-v2-waiting-border bg-v2-waiting-surface px-v2-12 py-v2-8 text-sm text-v2-waiting" role="alert">{{ t("assessments.import.missingRef") }}</p>
      <div class="flex flex-wrap gap-v2-8">
        <UiButton v-if="flow.mappingChanged.value" variant="outline" :loading="busy" @click="flow.check(true)"><RotateCcw class="size-4" aria-hidden="true" /> {{ t("assessments.import.recheck") }}</UiButton>
        <UiButton :disabled="!canTry" :loading="busy" data-testid="import-dry-run" @click="flow.dryRun"><FlaskConical class="size-4" aria-hidden="true" /> {{ t("assessments.import.dryRun") }}</UiButton>
      </div>
      <UiSection :title="t(trial ? 'assessments.import.trialTitle' : 'assessments.import.previewTitle')" :description="trial ? t('assessments.import.trialHint') : undefined" :level="3">
        <AssessmentImportHouseholds :households="(trial ?? preview).households" :summary="(trial ?? preview).summary" :outcome="!!trial" />
      </UiSection>
      <div v-if="trial" class="flex flex-wrap gap-v2-8">
        <UiButton :disabled="!toImport || flow.mappingChanged.value" :loading="busy" data-testid="import-commit" @click="flow.commit">
          <Upload class="size-4" aria-hidden="true" /> {{ t("assessments.import.commit", { n: toImport }, toImport) }}
        </UiButton>
      </div>
    </template>

    <template v-if="step === 'done' && result">
      <UiSection :title="t('assessments.import.doneTitle')" :level="3">
        <AssessmentImportHouseholds :households="result.households" :summary="result.summary" outcome />
      </UiSection>
      <UiButton variant="outline" data-testid="import-again" @click="flow.reset">{{ t("assessments.import.again") }}</UiButton>
    </template>

    <AssessmentImportHistory ref="history" />
  </div>
</template>
