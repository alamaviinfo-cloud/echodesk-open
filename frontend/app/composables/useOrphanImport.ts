import { computed, ref, shallowRef } from "vue";
import type { ExistingMode, ImportPreview, ImportResult } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";
import { mappingOf, type DuplicateMode, type Mapping } from "~/utils/orphanImport";

type Busy = "" | "preview" | "trial" | "commit";

/**
 * Shared table-import codes whose shared words speak of another import (volunteers: "ad, soyad ve e-posta"). Every
 * other code — the identity refusals included — is the server's own text (`errors.error.*`).
 */
const OWN_WORDS: Record<string, string> = {
  "error.import.required_fields_missing": "orphans.import.requiredMissing",
};

/**
 * The orphan table import's flow (backend api/orphans/import_routes.py): pick a file → preview with the server's
 * column guess → change the mapping (each change previews again) → dry run → import. The picked file stays only in
 * this composable's memory and is sent again for the dry run and the import, so the server re-reads and re-checks
 * every row and identity cells never travel back to the browser. A changed mapping or duplicate choice drops the dry
 * run: the import is offered only for what was tried.
 */
export function useOrphanImport() {
  const { t } = useI18n();
  const api = useApi();
  const toast = useToast();
  const orphans = useOrphans();

  const file = shallowRef<File | null>(null);
  const preview = ref<ImportPreview | null>(null);
  const mapping = ref<Mapping>([]);
  const onDuplicate = ref<DuplicateMode>("skip");
  // "Update existing files": a row naming an existing file (legacy code / system file number) updates it.
  const onExisting = ref<ExistingMode>("skip");
  const trial = ref<ImportResult | null>(null);
  const imported = ref<ImportResult | null>(null);
  const busy = ref<Busy>("");
  const error = ref("");

  const ready = computed(() => !!preview.value && !preview.value.missing_required.length && busy.value !== "preview");
  const canImport = computed(() => ready.value && !!trial.value && trial.value.created + (trial.value.updated ?? 0) > 0);

  function explain(err: unknown): string {
    const own = OWN_WORDS[String((err as { detail?: unknown } | null)?.detail ?? "")];
    return own ? t(own) : api.resolveError(err);
  }

  let seq = 0;
  async function read(next?: Mapping) {
    const upload = file.value;
    if (!upload) return;
    const id = ++seq;
    busy.value = "preview";
    error.value = "";
    trial.value = null;
    try {
      const answer = await orphans.importPreview(upload, next, onExisting.value);
      if (id !== seq) return;
      preview.value = answer;
      mapping.value = mappingOf(answer);
    } catch (err) {
      if (id !== seq) return;
      error.value = explain(err);
      if (preview.value) mapping.value = mappingOf(preview.value);
    } finally {
      if (id === seq) busy.value = "";
    }
  }

  /**
   * The file an import belongs to. Only `choose()` moves it (a new file, or the page dropping the file on a charity
   * switch), never a changed mapping: an import the server finished is always reported for the file it was sent for.
   */
  let owner = 0;

  /** A new file (or none) starts over; answers about the earlier file are dropped. Ignored while an import runs. */
  function choose(picked: File | null) {
    if (busy.value === "commit") return;
    drop(picked);
  }

  /** Starts over unconditionally (a charity switch): an import still running is no longer reported here. */
  function drop(picked: File | null = null) {
    seq += 1;
    owner += 1;
    file.value = picked;
    preview.value = null;
    mapping.value = [];
    onDuplicate.value = "skip";
    onExisting.value = "skip";
    trial.value = null;
    imported.value = null;
    error.value = "";
    busy.value = "";
    if (picked) void read();
  }

  /** A new column choice previews again; ignored while an import runs (the import sends the mapping it started with). */
  function remap(next: Mapping) {
    if (busy.value === "commit") return;
    mapping.value = next;
    void read(next);
  }

  function setDuplicateMode(mode: DuplicateMode) {
    onDuplicate.value = mode;
    trial.value = null;
  }

  /** The update choice changes what each row does (and what must be mapped): the preview is read again. */
  function setExistingMode(mode: ExistingMode) {
    if (busy.value === "commit" || mode === onExisting.value) return;
    onExisting.value = mode;
    trial.value = null;
    void read(mapping.value.length ? mapping.value : undefined);
  }

  interface RunAnswer {
    /** The server's answer, when it still belongs to what is on screen. */
    result: ImportResult | null;
    /** The server answered (also when the answer no longer belongs here). */
    answered: boolean;
  }

  /**
   * A dry run or the import. A dry run belongs to this file and mapping (any change drops it); the import belongs to
   * the file (`owner`): after `choose()` its answer is not shown, so another organization never sees these rows.
   */
  async function run(dryRun: boolean): Promise<RunAnswer> {
    const upload = file.value;
    if (!upload || !ready.value || busy.value) return { result: null, answered: false };
    const [id, own] = [seq, owner];
    const live = () => (dryRun ? id === seq : own === owner);
    busy.value = dryRun ? "trial" : "commit";
    try {
      const result = await orphans.importCommit(upload, mapping.value, { dry_run: dryRun, on_duplicate: onDuplicate.value, on_existing: onExisting.value });
      return { result: live() ? result : null, answered: true };
    } catch (err) {
      if (live()) toast.error(explain(err));
      return { result: null, answered: false };
    } finally {
      if (live()) busy.value = "";
    }
  }

  async function tryRun() {
    const id = seq;
    const { result } = await run(true);
    if (id === seq) trial.value = result;
  }

  /**
   * The real import; afterwards the file leaves memory, so the same rows are never sent twice by accident. True when
   * the server imported, also if the file was dropped meanwhile (the caller reads the earlier imports again).
   */
  async function commit(): Promise<boolean> {
    const { result, answered } = await run(false);
    if (result) {
      choose(null);
      imported.value = result;
    }
    return answered;
  }

  async function downloadTemplate() {
    try {
      await orphans.importTemplate();
    } catch (err) {
      toast.error(api.resolveError(err));
    }
  }

  return { file, preview, mapping, onDuplicate, onExisting, trial, imported, busy, error, ready, canImport, choose, drop, remap, setDuplicateMode, setExistingMode, tryRun, commit, downloadTemplate };
}
