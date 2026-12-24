<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import type { useOrphanImport } from "~/composables/useOrphanImport";
import OrphanImportUpload from "~/components/orphans/OrphanImportUpload.vue";
import OrphanImportMapping from "~/components/orphans/OrphanImportMapping.vue";
import OrphanImportExistingOption from "~/components/orphans/OrphanImportExistingOption.vue";
import OrphanImportSummary from "~/components/orphans/OrphanImportSummary.vue";
import OrphanImportRows from "~/components/orphans/OrphanImportRows.vue";
import OrphanImportCamRun from "~/components/orphans/cam/OrphanImportCamRun.vue";
import OrphanImportCamDone from "~/components/orphans/cam/OrphanImportCamDone.vue";

/**
 * Glass `/orphans/import`: the same flow (`useOrphanImport`) as four
 * steps, Upload → Columns → Check → Import, each sliding in on the spring. A read file moves on to Columns by itself;
 * a sheet without its required columns cannot go past Columns. A new file, a cleared one or a charity switch starts
 * over at Upload. The finish replaces the steps until "New import".
 */
const props = defineProps<{ flow: ReturnType<typeof useOrphanImport>; identity: boolean }>();
const emit = defineEmits<{ committed: [] }>();
const { t } = useI18n();
const { file, preview, mapping, onDuplicate, onExisting, trial, imported, busy, error, ready, canImport } = props.flow;

const KEYS = ["upload", "columns", "check", "run"] as const;
const steps = computed(() => KEYS.map((key) => ({ key, label: t(`orphans.import.cam.steps.${key}`) })));
const step = ref(0);
const reached = ref(0);
// No slide on the first step shown: only a move animates.
const direction = ref<"forward" | "back" | undefined>(undefined);
const stepper = ref<{ focusHeading: () => void } | null>(null);

const fieldOrder = computed(() => preview.value?.fields.map((field) => field.key) ?? []);
const duplicates = computed(() => (preview.value ? preview.value.summary.duplicates_existing + preview.value.summary.duplicates_in_file : 0));
const canNext = computed(() => (step.value === 0 ? !!preview.value && busy.value !== "preview" : ready.value));
// In the glass design a refused file says what to do first; the server's own reason follows.
const uploadError = computed(() => (preview.value || !error.value ? "" : `${t("orphans.import.cam.unreadable")} ${error.value}`));

function go(to: number) {
  if (busy.value === "commit" || to === step.value || to < 0 || to >= KEYS.length) return;
  direction.value = to < step.value ? "back" : "forward";
  step.value = to;
  reached.value = Math.max(reached.value, to);
  void nextTick(() => stepper.value?.focusHeading());
}

watch(preview, (next, before) => {
  if (next && !before && step.value === 0) go(1);
});
// Any other file (or none) starts over: nothing reached with the file before stays pickable.
watch(file, () => {
  [step.value, reached.value, direction.value] = [0, 0, undefined];
});

async function commit() {
  if (await props.flow.commit()) emit("committed");
}
</script>

<template>
  <div class="space-y-v2-16" data-testid="import-cam-wizard">
    <OrphanImportCamDone v-if="imported" :result="imported" @again="flow.choose(null)" />
    <template v-else>
      <UiStepper ref="stepper" :steps="steps" :current="step" :reached="reached" linear :label="t('orphans.import.cam.stepsLabel')" @select="go" />
      <div :key="KEYS[step]" class="cam-import-step space-y-v2-16" :data-dir="direction" :data-testid="`import-cam-step-${KEYS[step]}`">
        <OrphanImportUpload
          v-if="step === 0"
          :file="file"
          :busy="busy === 'preview' && !preview"
          :error="uploadError"
          :identity="identity"
          @choose="flow.choose"
          @template="flow.downloadTemplate"
        />
        <template v-else-if="preview">
          <div v-if="step === 1" class="space-y-v2-16">
            <OrphanImportExistingOption :model-value="onExisting" :disabled="busy === 'preview' || busy === 'commit'" @update:model-value="flow.setExistingMode" />
            <OrphanImportMapping :preview="preview" :mapping="mapping" :busy="busy === 'preview' || busy === 'commit'" :error="error" @update:mapping="flow.remap" />
          </div>
          <div v-else-if="step === 2" class="space-y-v2-16">
            <OrphanImportSummary :summary="preview.summary" :update="preview.on_existing === 'update'" />
            <OrphanImportRows :rows="preview.rows" :field-order="fieldOrder" />
          </div>
          <OrphanImportCamRun
            v-else
            :duplicate-mode="onDuplicate"
            :update="onExisting === 'update'"
            :duplicates="duplicates"
            :trial="trial"
            :busy="busy"
            :ready="ready"
            :can-import="canImport"
            @duplicate="flow.setDuplicateMode"
            @try="flow.tryRun"
            @commit="commit"
          />
        </template>
      </div>
      <div class="flex items-center gap-v2-8 border-t border-v2-border pt-v2-12" data-testid="import-cam-footer">
        <UiButton v-if="step > 0" variant="ghost" :disabled="busy === 'commit'" data-testid="import-cam-back" @click="go(step - 1)">{{ t("orphans.import.cam.back") }}</UiButton>
        <span class="flex-1" />
        <UiButton v-if="step < KEYS.length - 1" :disabled="!canNext" data-testid="import-cam-next" @click="go(step + 1)">{{ t("orphans.import.cam.next") }}</UiButton>
      </div>
    </template>
  </div>
</template>
