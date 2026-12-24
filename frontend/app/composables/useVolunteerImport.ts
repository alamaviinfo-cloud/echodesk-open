import type {
  VolunteerImportOptions, VolunteerImportPreview, VolunteerImportResult,
} from "~/types/volunteerImport";
import { sameMapping } from "~/utils/volunteerImport";

export type ImportStep = "upload" | "mapping" | "preview" | "result";

/**
 * State of the volunteer import dialog: upload → mapping → preview → result.
 * The file stays in memory: the preview is re-requested with an edited mapping, and the
 * commit sends the file again (the server re-checks every row and never needs the
 * sensitive values back from the browser).
 */
export function useVolunteerImport(charityId: () => string) {
  const api = useApi();
  const toast = useToast();

  const step = ref<ImportStep>("upload");
  const file = ref<File | null>(null);
  const preview = ref<VolunteerImportPreview | null>(null);
  const mapping = ref<(string | null)[]>([]);
  const options = ref<VolunteerImportOptions>({ on_duplicate: "skip", default_status: "applied" });
  const result = ref<VolunteerImportResult | null>(null);
  const busy = ref(false);
  const error = ref("");

  const base = () => `/charities/${charityId()}/volunteers/import`;
  const previewedMapping = computed(() => preview.value?.columns.map((c) => c.field) ?? []);

  function form(extra: Record<string, unknown>): FormData {
    const data = new FormData();
    data.append("file", file.value as File);
    for (const [key, value] of Object.entries(extra)) data.append(key, JSON.stringify(value));
    return data;
  }

  async function requestPreview(withMapping: boolean): Promise<boolean> {
    busy.value = true;
    error.value = "";
    try {
      const body = form(withMapping ? { mapping: mapping.value } : {});
      preview.value = await api.postFile<VolunteerImportPreview>(`${base()}/preview`, body);
      mapping.value = preview.value.columns.map((c) => c.field);
      if (!preview.value.can_update && options.value.on_duplicate === "update_empty") options.value.on_duplicate = "skip";
      return true;
    } catch (err) {
      error.value = api.resolveError(err);
      return false;
    } finally {
      busy.value = false;
    }
  }

  async function choose(picked: File | null) {
    file.value = picked;
    preview.value = null;
    if (picked && (await requestPreview(false))) step.value = "mapping";
  }

  /** Mapping confirmed: re-check the rows only when the mapping changed. */
  async function confirmMapping() {
    if (sameMapping(mapping.value, previewedMapping.value) || (await requestPreview(true))) step.value = "preview";
  }

  async function commit() {
    if (!file.value || busy.value) return;
    busy.value = true;
    try {
      result.value = await api.postFile<VolunteerImportResult>(
        `${base()}/commit`,
        form({ mapping: mapping.value, options: options.value }),
      );
      step.value = "result";
    } catch (err) {
      toast.error(api.resolveError(err));
    } finally {
      busy.value = false;
    }
  }

  async function downloadTemplate() {
    try {
      await api.download(`${base()}/template.xlsx`);
    } catch (err) {
      toast.error(api.resolveError(err));
    }
  }

  function back() {
    if (step.value === "preview") step.value = "mapping";
    else if (step.value === "mapping") reset();
  }

  function reset() {
    step.value = "upload";
    file.value = null;
    preview.value = null;
    mapping.value = [];
    result.value = null;
    error.value = "";
    options.value = { on_duplicate: "skip", default_status: "applied" };
  }

  return { step, file, preview, mapping, options, result, busy, error, choose, confirmMapping, commit, downloadTemplate, back, reset };
}
