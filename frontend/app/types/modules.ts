/** The modules an organization can switch on or off (backend `apps/modules/catalog.py`). */
export type ModuleKey = "beneficiaries" | "orphans" | "surveys" | "applications" | "volunteers";

/** One row of `GET /charities/{id}/modules` (settings → Modules). */
export interface ModuleState {
  key: ModuleKey;
  /** On right now. */
  enabled: boolean;
  /** The organization's own switch (the default unless changed). */
  chosen: boolean;
  default_on: boolean;
  /** Modules it cannot work without. */
  requires: ModuleKey[];
  missing_requires: ModuleKey[];
}
