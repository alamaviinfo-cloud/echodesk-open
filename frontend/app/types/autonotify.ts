/** Automatic notifications: the shapes of `/charities/{id}/auto-notifications/…` (backend `api/autonotify/schemas.py`). */

export type AutoNotifyLocale = "tr" | "en" | "ar";
export type AutoNotifyChannel = "email";
export type AutoNotifyCategory = "transactional" | "reminder";
export type AutoNotifyTrigger = "offset" | "immediate";
export type AutoNotifyTextField = "subject" | "body";

export interface AutoNotifyText {
  subject: string;
  body: string;
}

export interface AutoNotifyEffectiveText extends AutoNotifyText {
  /** The fields staff rewrote (at the organization or this scope); the rest are the built-in text. */
  customized: AutoNotifyTextField[];
}

export interface AutoNotifyPlaceholder {
  key: string;
  label_key: string;
  /** A sample value per language, for the editor's hints. */
  sample: Record<string, string>;
}

/** The organization-wide rule as it applies (`offset_minutes` null for immediate rules). */
export interface AutoNotifyRuleState {
  enabled: boolean;
  offset_minutes: number | null;
  channels: AutoNotifyChannel[];
}

export interface AutoNotifyRule {
  key: string;
  label_key: string;
  description_key: string;
  module: string | null;
  record_kind: string;
  record_kind_label_key: string;
  category: AutoNotifyCategory;
  trigger: AutoNotifyTrigger;
  anchor: string | null;
  anchor_label_key: string | null;
  /** Signed minutes from the anchor (negative = before); null for immediate rules. */
  offset_minutes: number | null;
  default_offset_minutes: number | null;
  min_offset_minutes: number | null;
  max_offset_minutes: number | null;
  audience: string;
  audience_label_key: string;
  audience_is_staff: boolean;
  enabled: boolean;
  default_enabled: boolean;
  channels: AutoNotifyChannel[];
  allowed_channels: AutoNotifyChannel[];
  default_channels: AutoNotifyChannel[];
  quiet_hours: boolean;
  unsubscribe_link: boolean;
  /** Transactional rules: the editor reminds that the text must stay transactional (no promotion). */
  transactional_note: boolean;
  repeatable: boolean;
  has_attachments: boolean;
  templates: Record<AutoNotifyLocale, AutoNotifyEffectiveText>;
  default_templates: Record<AutoNotifyLocale, AutoNotifyText>;
  placeholders: AutoNotifyPlaceholder[];
  buttons: { key: string; label: Record<string, string>; primary: boolean }[];
  /** `"<record kind>:<id>"` when read for one record, else null (the organization). */
  scope: string | null;
  scope_kinds: string[];
  overridden: { org: boolean; scope: boolean };
  /** Read for a record (`scope`): the organization-wide rule this one departs from; null at the organization. */
  org_state: AutoNotifyRuleState | null;
  updated_at: string | null;
}

/** A field left out keeps its value; `null` inherits again (the built-in rule, or the organization's for a scope). */
export type AutoNotifyTextPatch = Partial<Record<AutoNotifyTextField, string | null>>;

export interface AutoNotifyRuleUpdate {
  enabled?: boolean | null;
  offset_minutes?: number | null;
  channels?: AutoNotifyChannel[] | null;
  /** A language set to null drops all its rewritten fields. */
  templates?: Partial<Record<AutoNotifyLocale, AutoNotifyTextPatch | null>>;
}

export interface AutoNotifyPreviewInput {
  locale?: AutoNotifyLocale;
  draft?: Partial<Record<AutoNotifyTextField, string>>;
}

export interface AutoNotifyPreview {
  locale: string;
  subject: string;
  body_text: string;
  body_html: string;
}

export interface AutoNotifyTestSent {
  /** The requester's own address, masked (`a***@x.org`). */
  sent_to: string;
}

export interface AutoNotifySettings {
  quiet_hours_enabled: boolean;
  /** "HH:MM" in the organization's time zone. */
  quiet_start: string;
  quiet_end: string;
  daily_cap: number;
  /** "" = the organization's name. */
  sender_name: string;
  reply_to: string;
  timezone: string;
  default_locale: string;
  retention_days: number;
  updated_at: string | null;
}

export type AutoNotifySettingsInput = Pick<
  AutoNotifySettings,
  "quiet_hours_enabled" | "quiet_start" | "quiet_end" | "daily_cap" | "sender_name" | "reply_to"
>;

export type AutoNotifySendStatus = "deferred" | "queued" | "sent" | "skipped" | "failed";

export interface AutoNotifyLogRow {
  id: number;
  rule_key: string;
  rule_label_key: string | null;
  record_kind: string;
  record_id: string;
  /** Read live, only for viewers who may see that kind of record; never an address. */
  record_label: string | null;
  recipient_ref: string;
  recipient_name: string | null;
  channel: AutoNotifyChannel;
  occurrence: string;
  category: AutoNotifyCategory;
  status: AutoNotifySendStatus;
  reason: string;
  /** E-mail rows: the mailer's own state. */
  delivery: "queued" | "sent" | "failed" | null;
  locale: string;
  due_at: string;
  sent_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AutoNotifyLogPage {
  items: AutoNotifyLogRow[];
  total: number;
  page: number;
  page_size: number;
}

export interface AutoNotifyLogFilters {
  /** `"<record kind>:<id>"`: that record's rows and its children's. */
  scope?: string;
  rule_key?: string;
  record_kind?: string;
  record_id?: string;
  channel?: AutoNotifyChannel;
  status?: AutoNotifySendStatus;
  reason?: string;
  /** Local calendar days (YYYY-MM-DD), both included. */
  from?: string;
  to?: string;
}
