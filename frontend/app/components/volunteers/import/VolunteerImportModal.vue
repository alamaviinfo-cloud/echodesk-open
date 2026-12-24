<script setup lang="ts">
import { ArrowLeft, Upload } from "lucide-vue-next";
import { useVolunteerImport, type ImportStep } from "~/composables/useVolunteerImport";
import { missingRequired, writeCount } from "~/utils/volunteerImport";

// Staff import of volunteers from Excel/CSV: upload → column mapping → checked preview
// with options → result (with the change-history link that undoes the whole import).
const props = defineProps<{ open: boolean; charityId: string }>();
const emit = defineEmits<{ close: []; imported: [] }>();

const { t } = useI18n();
const flow = useVolunteerImport(() => props.charityId);
const { step, preview, mapping, options, result, busy } = flow;
const STEPS: ImportStep[] = ["upload", "mapping", "preview", "result"];

watch(() => props.open, (open) => { if (open) flow.reset(); });
watch(step, (now) => { if (now === "result") emit("imported"); });

const stepIndex = computed(() => STEPS.indexOf(step.value));
const toWrite = computed(() => (preview.value ? writeCount(preview.value.rows, options.value.on_duplicate) : 0));
const mappingIncomplete = computed(() => missingRequired(mapping.value).length > 0);
// Work in progress: closing asks before throwing the checked file away.
const inProgress = computed(() => step.value === "mapping" || step.value === "preview");
</script>

<template>
  <UiModal
    :open="open"
    :title="t('volunteerImport.title')"
    size="xl"
    :dirty="inProgress"
    :guard="false"
    @close="emit('close')"
  >
    <ol class="mb-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs" :aria-label="t('volunteerImport.stepsLabel')">
      <li
        v-for="(key, index) in STEPS"
        :key="key"
        class="inline-flex items-center gap-1.5"
        :class="index === stepIndex ? 'font-semibold text-primary-700' : index < stepIndex ? 'text-slate-700' : 'text-slate-500'"
        :aria-current="index === stepIndex ? 'step' : undefined"
      >
        <span
          class="grid size-5 place-items-center rounded-full text-[11px] tabular-nums"
          :class="index <= stepIndex ? 'bg-primary-600 text-white' : 'bg-slate-200 text-slate-600'"
          aria-hidden="true"
        >{{ index + 1 }}</span>
        {{ t(`volunteerImport.steps.${key}`) }}
      </li>
    </ol>

    <VolunteerImportUpload
      v-if="step === 'upload'"
      :busy="busy"
      :error="flow.error.value"
      @choose="flow.choose"
      @template="flow.downloadTemplate"
    />
    <VolunteerImportMapping
      v-else-if="step === 'mapping' && preview"
      v-model="mapping"
      :columns="preview.columns"
      :fields="preview.fields"
      :file-name="preview.file_name"
      :row-count="preview.summary.total"
    />
    <VolunteerImportPreview v-else-if="step === 'preview' && preview" v-model:options="options" :preview="preview" />
    <VolunteerImportResult v-else-if="step === 'result' && result" :result="result" @navigate="emit('close')" />
    <p v-if="step === 'mapping' && flow.error.value" class="mt-3 text-sm text-red-700" role="alert">{{ flow.error.value }}</p>

    <template #footer>
      <template v-if="step === 'upload'">
        <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      </template>
      <template v-else-if="step === 'mapping' || step === 'preview'">
        <UiButton variant="outline" :disabled="busy" data-testid="import-back" @click="flow.back">
          <!-- Phones: arrow only, so the long commit label keeps the footer on one row. -->
          <ArrowLeft class="size-4" aria-hidden="true" />
          <span class="sr-only sm:not-sr-only">{{ t(step === "mapping" ? "volunteerImport.otherFile" : "volunteerImport.backToMapping") }}</span>
        </UiButton>
        <UiButton
          v-if="step === 'mapping'"
          :disabled="mappingIncomplete"
          :loading="busy"
          data-testid="import-next"
          @click="flow.confirmMapping"
        >
          {{ t("volunteerImport.toPreview") }}
        </UiButton>
        <UiButton v-else :disabled="!toWrite" :loading="busy" data-testid="import-commit" @click="flow.commit">
          <Upload class="size-4" /> {{ t("volunteerImport.commit", { n: toWrite }) }}
        </UiButton>
      </template>
      <template v-else>
        <UiButton variant="outline" data-testid="import-again" @click="flow.reset">{{ t("volunteerImport.again") }}</UiButton>
        <UiButton data-testid="import-done" @click="emit('close')">{{ t("volunteerImport.done") }}</UiButton>
      </template>
    </template>
  </UiModal>
</template>
