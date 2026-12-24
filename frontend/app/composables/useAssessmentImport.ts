import { computed, ref } from "vue";
import type { ImportCommit, ImportPreview } from "~/types/assessments";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";

export type AssessmentImportStep = "upload" | "preview" | "trial" | "done";

const same = (a: (string | null)[], b: (string | null)[]) => a.length === b.length && a.every((value, i) => value === b[i]);

/**
 * The table import of households, assessments and rosters: upload (+ round) → preview with the column mapping →
 * "Dry run" (a dry-run commit: the real save, rolled back) → "Import". The file stays in this tab's
 * memory and goes again with every call with the mapping; rows never travel back from the browser.
 */
export function useAssessmentImport() {
  const assessments = useAssessmentsApi();
  const step = ref<AssessmentImportStep>("upload");
  const file = ref<File | null>(null);
  const roundId = ref("");
  const preview = ref<ImportPreview | null>(null);
  const mapping = ref<(string | null)[]>([]);
  const trial = ref<ImportCommit | null>(null);
  const result = ref<ImportCommit | null>(null);
  const busy = ref(false);
  const error = ref("");

  const previewed = computed(() => preview.value?.columns.map((c) => c.field) ?? []);
  const mappingChanged = computed(() => !!preview.value && !same(mapping.value, previewed.value));
  const missingRef = computed(() => !mapping.value.includes("household_ref"));

  async function run<T>(call: () => Promise<T>): Promise<T | null> {
    busy.value = true;
    error.value = "";
    try {
      return await call();
    } catch (err) {
      error.value = assessments.resolveError(err);
      return null;
    } finally {
      busy.value = false;
    }
  }

  async function check(withMapping: boolean) {
    if (!file.value) return;
    const found = await run(() => assessments.importPreview(file.value!, roundId.value || null, withMapping ? mapping.value : null));
    if (!found) return;
    preview.value = found;
    mapping.value = found.columns.map((c) => c.field);
    trial.value = null;
    step.value = "preview";
  }

  async function choose(picked: File | null) {
    file.value = picked;
    preview.value = null;
    if (picked) await check(false);
  }

  async function dryRun() {
    if (!file.value || !roundId.value) return;
    if (mappingChanged.value) await check(true);
    const found = await run(() => assessments.importCommit(file.value!, roundId.value, mapping.value, true));
    if (found) {
      trial.value = found;
      step.value = "trial";
    }
  }

  async function commit() {
    if (!file.value || !roundId.value) return;
    const found = await run(() => assessments.importCommit(file.value!, roundId.value, mapping.value, false));
    if (found) {
      result.value = found;
      step.value = "done";
    }
  }

  function reset() {
    step.value = "upload";
    file.value = null;
    preview.value = null;
    mapping.value = [];
    trial.value = null;
    result.value = null;
    error.value = "";
  }

  return { step, file, roundId, preview, mapping, trial, result, busy, error, mappingChanged, missingRef, choose, check, dryRun, commit, reset };
}
