// Change history: GET/POST /charities/{id}/history…

export type ChangeSource = "user" | "import" | "system" | "revert";
export type ChangeAction = "create" | "update" | "delete" | "restore";

export interface HistoryPerson {
  id: string;
  name: string;
}

export interface FieldChange {
  field: string;
  old: unknown;
  new: unknown;
  /** Names of the linked records when the field is a foreign key. */
  old_label?: string | null;
  new_label?: string | null;
}

export interface ChangeRoot {
  model: string;
  id: string;
  repr: string;
}

export interface ChangeEntry {
  id: string;
  created_at: string;
  /** null = the system. */
  actor: HistoryPerson | null;
  source: ChangeSource;
  /** What wrote it when it was not a form: "import:beneficiaries"… */
  label: string;
  /** Entries written by one request or import share it. */
  request_id: string;
  module: string;
  /** "app_label.Model", e.g. "beneficiaries.Household". */
  model: string;
  object_id: string;
  object_repr: string;
  action: ChangeAction;
  /** The change only flipped `is_deleted`. */
  soft: boolean;
  /** update: the changed fields; create/delete: the record's values (the other side null). */
  changes: FieldChange[];
  /** Sensitive fields that changed; their values are never stored. */
  hidden_fields: string[];
  root: ChangeRoot;
  revertable: boolean;
  /** This viewer may undo it now. */
  can_revert: boolean;
  reverted_at: string | null;
  reverted_by: HistoryPerson | null;
  /** This entry undid that entry. */
  revert_of: string | null;
}

export interface ChangePage {
  results: ChangeEntry[];
  has_more: boolean;
}

export interface RevertResult {
  reverted: number;
  skipped: number;
  /** Sensitive fields a recreated record comes back without. */
  lost_fields: string[];
}

export interface HistoryQuery {
  root_model?: string;
  root_id?: string;
  model?: string;
  object_id?: string;
  actor_id?: string;
  mine?: boolean;
  source?: string;
  module?: string;
  action?: string;
  request_id?: string;
  /** YYYY-MM-DD */
  date_from?: string;
  date_to?: string;
  q?: string;
}

/** Consecutive entries of one request: one user action or import. */
export interface HistoryStep {
  key: string;
  requestId: string;
  entries: ChangeEntry[];
  /** Entries in this step the viewer may undo. */
  revertable: ChangeEntry[];
}

/** The /history page filters as they live in the URL query. */
export interface HistoryFilterValues {
  module: string;
  source: string;
  action: string;
  actor: string;
  from: string;
  to: string;
  q: string;
  mine: boolean;
  /** One request only (an import): linked from the volunteer import result. */
  request_id: string;
}
