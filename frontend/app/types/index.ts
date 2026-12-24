export interface User {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  phone: string;
  full_name?: string;
  /** Platform admin: may create organizations. */
  is_superuser?: boolean;
}

export interface Charity {
  id: string;
  name: string;
  slug: string;
  description: string;
  website: string;
  email: string;
  phone: string;
  address: string;
  logo: string;
  is_active: boolean;
  /** Privacy notice linked from public forms ("" when not set). */
  privacy_policy_url?: string;
  /** The charity's base currency (ISO code), null until one is set. */
  base_currency_code?: string | null;
  timezone?: string;
  default_locale?: "tr" | "en";
  /** "#RRGGBB" or "" (product theme). */
  primary_color?: string;
  created_at: string;
}

export interface MembershipTeam {
  id: string;
  slug: string;
  name: string;
  icon: string;
  color: string;
  role: string;
  is_lead: boolean;
}

export interface Membership {
  id: string;
  user_id: string;
  user_email: string;
  user_name: string;
  charity_id: string;
  status: "pending" | "active" | "suspended";
  is_owner: boolean;
  joined_at: string;
  roles: string[];
  /** Same order as `roles`. */
  role_ids?: string[];
  teams: MembershipTeam[];
}

export interface TeamMember {
  id: string;
  membership_id: string;
  user_id: string;
  user_name: string;
  user_email: string;
  role: string;
  is_lead: boolean;
  joined_at: string;
}

export interface Team {
  id: string;
  charity_id: string;
  slug: string;
  name: string;
  description: string;
  icon: string;
  color: string;
  is_system: boolean;
  sort_order: number;
  members_count: number;
  members: TeamMember[];
  created_at: string;
  updated_at: string;
}

export interface Permission {
  id: string;
  codename: string;
  name: string;
  category_name: string;
}

export interface Role {
  id: string;
  name: string;
  description: string;
  is_system: boolean;
  is_default: boolean;
  hierarchy_level: number;
  permissions: string[];
  /** Members currently holding the role. */
  member_count?: number;
}

export interface UserPermissions {
  user_id: string;
  charity_id: string;
  roles: string[];
  permissions: string[];
  membership_id?: string | null;
  /** The caller owns the organization (`Membership.is_owner`), whatever their role is called. */
  is_owner?: boolean;
}

/** `GET /charities/{id}/bootstrap`: what the app loads when it opens on an organization, in one request. */
export interface CharityBootstrap {
  charity: Charity;
  permissions: UserPermissions;
  /** The modules that are on. */
  modules: import("./modules").ModuleKey[];
  /** The bell's badge. */
  unread_notifications: number;
}

export interface Invitation {
  id: string;
  email: string;
  status: "pending" | "accepted" | "declined" | "expired";
  role_id: string | null;
  role_name?: string;
  /** `role_name` is a system role's code name: shown by its label. */
  role_is_system?: boolean;
  invited_by_name?: string;
  created_at: string;
  expires_at: string;
  /** Only right after (re)sending, while the server cannot deliver e-mail: the link to hand over. Never in lists. */
  invite_url?: string | null;
}

/** Public view of an invitation for the acceptance page (/invite/<token>). */
export interface InvitationPreview {
  id: string;
  charity_name: string;
  role_name: string;
  /** `role_name` is a system role's code name (Member, Staff…): shown with the e-mail's label. */
  role_is_system?: boolean;
  invited_by_name: string;
  /** Masked address the invitation was sent to, e.g. "a***@example.org". */
  email_hint: string;
  status: "pending" | "accepted" | "declined" | "expired";
  expires_at: string;
  /** True only while pending and an account with the invited e-mail already exists (opens sign-in first). */
  has_account?: boolean;
  charity_logo?: string;
  charity_color?: string;
}

export type BeneficiaryStatus =
  | "registered"
  | "verified"
  | "served"
  | "inactive"
  | "archived";

export interface Beneficiary {
  id: string;
  household_id: string | null;
  code: string;
  first_name: string;
  last_name: string;
  full_name: string;
  date_of_birth: string | null;
  /** The birth date's year, or, without one, the year a needs-assessment roster gave for this person. */
  birth_year?: number | null;
  /** True when `age` comes from `birth_year` alone (no birth date): shown as "~". */
  age_estimated?: boolean;
  age: number | null;
  gender: string;
  relation: string;
  is_head: boolean;
  community: string;
  national_id_number: string;
  phone: string;
  vulnerability: string;
  disability_type?: string;
  marital_status?: string;
  language?: string;
  document_type?: string;
  status: BeneficiaryStatus;
  leaved_at: string | null;
  leaved_reason: string;
  notes: string;
  /** When the person gave consent to record their data (null: not recorded). */
  consent_data_at?: string | null;
  /** People already registered who may be this person (the detail only). */
  possible_duplicate_ids?: string[] | null;
  created_at: string;
  /** The version sent back as `If-Match` by the edit form. */
  updated_at?: string;
  /** ID number, phone, vulnerability, disability and notes were blanked: no beneficiaries.view_sensitive. */
  sensitive_hidden?: boolean;
}

export interface BeneficiaryStatusLog {
  id: string;
  from_status: string;
  to_status: string;
  changed_by_id: string | null;
  changed_by_name: string;
  changed_at: string;
  note: string;
}

export interface BeneficiaryNote {
  id: string;
  note: string;
  created_by_id: string | null;
  created_by_name: string;
  created_at: string;
}

export interface BeneficiaryHousehold {
  id: string;
  code: string;
  head_name: string;
  phone: string;
  email: string;
  community: string;
  address: string;
  district: string;
  city: string;
  country: string;
  family_size: number | null;
  is_refugee: boolean;
  income_level?: string;
  shelter_type?: string;
  status: string;
  member_count: number;
  notes: string;
  created_at: string;
  /** The version sent back as `If-Match` by an in-place save. */
  updated_at?: string;
  female_headed?: boolean;
  members?: Beneficiary[];
  /** Phone, email, address, income level and notes were blanked: no beneficiaries.view_sensitive. */
  sensitive_hidden?: boolean;
}

export interface BeneficiaryImportRow {
  first_name: string;
  last_name: string;
  gender: string;
  date_of_birth: string;
  community: string;
  national_id_number: string;
  phone: string;
  vulnerability: string;
  relation: string;
  household_code: string;
  household_head: string;
}

export interface BeneficiaryImportPreview {
  total: number;
  valid_count: number;
  error_count: number;
  duplicate_count: number;
  columns_detected: string[];
  rows: { row: number; data: BeneficiaryImportRow; valid: boolean; errors: string[]; duplicate: boolean }[];
}

export interface Distribution {
  id: string;
  beneficiary_id: string | null;
  beneficiary_name: string;
  household_id: string | null;
  household_code: string;
  aid_type: string;
  description: string;
  quantity: number;
  unit: string;
  value: number | null;
  currency_code: string;
  distributed_at: string | null;
  distributed_by_id: string | null;
  distributed_by_name: string;
  id_verified: boolean;
  signature_url: string;
  signed_at: string | null;
  status: string;
  notes: string;
  created_at: string;
}

export interface BeneficiaryFeedbackItem {
  id: string;
  beneficiary_id: string | null;
  beneficiary_name: string;
  household_id: string | null;
  household_code: string;
  type: string;
  channel: string;
  category: string;
  subject: string;
  message: string;
  is_sensitive: boolean;
  status: string;
  assigned_to_id: string | null;
  assigned_to_name: string;
  resolution: string;
  resolved_at: string | null;
  satisfaction: number | null;
  contact_name: string;
  contact_phone: string;
  source: string;
  created_at: string;
  /** Complainant contact (and a sensitive item's subject/message) were blanked for this role. */
  sensitive_hidden?: boolean;
}

export interface FeedbackCounts {
  total: number;
  open: number;
  resolved: number;
  avg_satisfaction: number | null;
  by_type: Record<string, number>;
}

export interface AidTypeReach {
  aid_type: string;
  count: number;
  value: number;
}

export interface ReachReport {
  total_distributions: number;
  unique_individuals_reached: number;
  unique_households_reached: number;
  total_value: number;
  /** One total per currency ("" = recorded without one); never summed across currencies. */
  value_by_currency?: { currency_code: string; total: number }[];
  by_aid_type: AidTypeReach[];
  individuals: number;
  households: number;
  by_community: Record<string, number>;
  by_vulnerability: Record<string, number>;
}

export interface PersonInfo {
  user_id: string | null;
  user_name: string;
  user_email: string;
  title: string;
}

export interface CharityProfile {
  city: string;
  postcode: string;
  country: string;
  contact_person: PersonInfo;
  updated_at: string;
}

// ── Volunteers ──

export type VolunteerStatus =
  | "applied"
  | "under_review"
  | "approved"
  | "active"
  | "inactive"
  | "rejected"
  | "risk"
  | "leaved";

export type VolunteerType =
  | "continuous"
  | "project_based"
  | "seasonal"
  | "event_based";

export type VolunteerGender = "male" | "female" | "other" | "prefer_not_to_say" | "";
export type VolunteerAvailabilityFrequency =
  | "flexible"
  | "weekdays"
  | "weekends"
  | "evenings"
  | "one_time"
  | "event_based"
  | "";
export type BackgroundCheckStatus = "not_required" | "pending" | "cleared" | "failed";
export type SkillProficiency = "beginner" | "intermediate" | "expert";
export type LanguageProficiency = "basic" | "conversational" | "fluent" | "native";
export type DocumentCategory = "resume" | "id_copy" | "background_check" | "other";
export interface VolunteerSkill {
  id: string;
  name: string;
  proficiency: SkillProficiency;
  years_experience: number | null;
  sort_order: number;
}

export interface VolunteerLanguageItem {
  id: string;
  language: string;
  proficiency: LanguageProficiency;
  can_read: boolean;
  can_write: boolean;
  can_speak: boolean;
  sort_order: number;
}

export interface VolunteerCertification {
  id: string;
  name: string;
  issuing_organization: string;
  issue_date: string | null;
  expiry_date: string | null;
  document_url: string;
  sort_order: number;
}

export interface VolunteerAvailabilitySlot {
  id: string;
  day_of_week: number;
  start_time: string;
  end_time: string;
  sort_order: number;
}

export interface VolunteerReference {
  id: string;
  name: string;
  relation: string;
  phone: string;
  email: string;
  years_known: number | null;
  notes: string;
  sort_order: number;
}

export interface VolunteerDocument {
  id: string;
  category: DocumentCategory;
  description: string;
  file_url: string;
  uploaded_at: string;
  sort_order: number;
}

export interface VolunteerStatusLogEntry {
  id: string;
  from_status: string;
  to_status: string;
  changed_by_id: string | null;
  changed_by_name: string;
  changed_at: string;
  /** Empty for people without `volunteers.view_risk`. */
  note: string;
  /** The server changed it from the volunteer's activity; no person did. */
  automatic: boolean;
}

export interface VolunteerRole {
  id: string;
  charity_id: string;
  slug: string;
  name: string;
  description: string;
  icon: string;
  color: string;
  is_system: boolean;
  sort_order: number;
}

export interface VolunteerTeamMembershipRef {
  id: string;
  team_id: string;
  team_slug: string;
  team_name: string;
  icon: string;
  color: string;
  role: string;
  is_lead: boolean;
  joined_at: string;
}

export interface Volunteer {
  id: string;
  charity_id: string;
  code: string;
  first_name: string;
  last_name: string;
  full_name: string;
  email: string;
  phone: string;
  photo_url: string;
  date_of_birth: string | null;
  gender: VolunteerGender;
  nationality: string;
  national_id_number: string;
  address_line1: string;
  address_line2: string;
  city: string;
  state: string;
  postcode: string;
  country: string;
  emergency_contact_name: string;
  emergency_contact_relation: string;
  emergency_contact_phone: string;
  emergency_contact_email: string;
  availability_frequency: VolunteerAvailabilityFrequency;
  hours_per_week_min: number | null;
  hours_per_week_max: number | null;
  willing_to_travel: boolean;
  travel_radius_km: number | null;
  earliest_start_date: string | null;
  commitment_months: number | null;
  allergies: string;
  medical_conditions: string;
  accessibility_needs: string;
  dietary_restrictions: string;
  background_check_status: BackgroundCheckStatus;
  background_check_consent_at: string | null;
  motivation: string;
  previous_experience: string;
  interests: string[];
  notes_internal: string;
  agreed_code_of_conduct_at: string | null;
  agreed_data_privacy_at: string | null;
  agreed_photo_release_at: string | null;
  agreed_terms_at: string | null;
  /** How staff obtained the consents (in_person, paper, online_form, email, phone, other). */
  consent_channel?: string;
  volunteer_type: VolunteerType;
  status: VolunteerStatus;
  applied_at: string;
  reviewed_at: string | null;
  interviewed_at: string | null;
  approved_at: string | null;
  activated_at: string | null;
  deactivated_at: string | null;
  rejected_at: string | null;
  rejection_reason: string;
  last_activity_at: string | null;
  leaved_at: string | null;
  leaved_reason: string;
  skills: VolunteerSkill[];
  languages: VolunteerLanguageItem[];
  certifications: VolunteerCertification[];
  availability_slots: VolunteerAvailabilitySlot[];
  references: VolunteerReference[];
  documents: VolunteerDocument[];
  possible_roles: VolunteerRole[];
  teams: VolunteerTeamMembershipRef[];
  created_by_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface VolunteerListItem {
  id: string;
  code: string;
  full_name: string;
  email: string;
  phone: string;
  status: VolunteerStatus;
  volunteer_type: VolunteerType;
  availability_frequency: string;
  photo_url: string;
  applied_at: string;
  last_activity_at: string | null;
  created_at: string;
  possible_role_slugs: string[];
  team_slugs: string[];
}

export interface VolunteerListResponse {
  count: number;
  results: VolunteerListItem[];
}

export interface ApiError {
  // Usually an error code string; some endpoints return a structured object
  // (e.g. 409 duplicate → { code, candidates }).
  detail: string | { code?: string; candidates?: unknown[]; blockers?: Record<string, number> };
  status: number;
  /** Other fields of the error body, kept as sent (e.g. a 409's `added`, `audience`, `recipients`). */
  [extra: string]: unknown;
}

export type TaskPriority = "low" | "normal" | "high" | "urgent";
export type TaskRecurrence = "none" | "daily" | "weekly" | "monthly";
export type TaskCustomFieldType = "text" | "number" | "select" | "date";

export interface TaskLabel {
  id: string;
  name: string;
  color: string;
}

export interface TaskBoardListItem {
  id: string;
  name: string;
  description: string;
  icon: string;
  color: string;
  is_archived: boolean;
  open_count: number;
  done_count: number;
  created_at: string;
}

export interface TaskSection {
  id: string;
  name: string;
  sort_order: number;
}

export interface TaskAssigneeRef {
  type: "member" | "volunteer";
  membership_id: string | null;
  volunteer_id: string | null;
  name: string;
  initials: string;
  avatar_url: string;
}

export interface TaskListItem {
  id: string;
  board_id: string;
  section_id: string | null;
  parent_id: string | null;
  title: string;
  is_completed: boolean;
  priority: TaskPriority;
  start_date: string | null;
  due_date: string | null;
  assignees: TaskAssigneeRef[];
  labels: TaskLabel[];
  subtask_count: number;
  subtask_done_count: number;
  comment_count: number;
  attachment_count: number;
  blocked_by_count: number;
  sort_order: number;
  created_at: string;
}

export interface TaskBoardDetail {
  id: string;
  name: string;
  description: string;
  icon: string;
  color: string;
  is_archived: boolean;
  sections: TaskSection[];
  custom_fields: TaskCustomFieldDef[];
  tasks: TaskListItem[];
  created_at: string;
}

/** A member or volunteer assigned to tasks on a board (GET .../task-boards/{id}/people). */
export interface TaskBoardPerson {
  kind: "member" | "volunteer";
  membership_id: string | null;
  volunteer_id: string | null;
  name: string;
  initials: string;
  avatar_url: string;
  open_count: number;
  completed_count: number;
}

export interface TaskComment {
  id: string;
  author_name: string;
  body: string;
  created_at: string;
}

export interface TaskAttachment {
  id: string;
  name: string;
  /** Per-viewer `/private-files/…` link: expires after 15–30 minutes, read the task again for a fresh one. */
  file_url: string;
  uploaded_by_name: string;
  uploaded_at: string;
}

export interface TaskActivityEntry {
  type: string;
  actor_name: string;
  meta: Record<string, unknown>;
  created_at: string;
}

export interface TaskBlockerRef {
  id: string;
  title: string;
  is_completed: boolean;
}

export interface TaskDetail {
  id: string;
  charity_id: string;
  board_id: string;
  board_name: string;
  section_id: string | null;
  parent_id: string | null;
  parent_title: string;
  title: string;
  description: string;
  is_completed: boolean;
  completed_at: string | null;
  completed_by_name: string;
  priority: TaskPriority;
  recurrence: TaskRecurrence;
  custom_values: Record<string, unknown>;
  start_date: string | null;
  due_date: string | null;
  assignees: TaskAssigneeRef[];
  collaborator_membership_ids: string[];
  labels: TaskLabel[];
  subtasks: TaskListItem[];
  blocked_by: TaskBlockerRef[];
  blocking: TaskBlockerRef[];
  comment_count: number;
  comments: TaskComment[];
  attachments: TaskAttachment[];
  activity: TaskActivityEntry[];
  created_by_name: string;
  created_at: string;
  updated_at: string;
}

export interface MyTaskItem {
  id: string;
  title: string;
  is_completed: boolean;
  priority: TaskPriority;
  due_date: string | null;
  board_id: string;
  board_name: string;
  labels: TaskLabel[];
  created_at: string;
}

export interface MyTasksResponse {
  count: number;
  overdue: number;
  results: MyTaskItem[];
}

/** `GET /my-tasks/counts`: badge numbers without the rows. */
export interface MyTaskCounts {
  open: number;
  overdue: number;
  today: number;
}

export interface TaskCustomFieldDef {
  id: string;
  name: string;
  field_type: TaskCustomFieldType;
  options: string[];
  sort_order: number;
}

export interface AppNotification {
  id: string;
  type: string;
  actor_name: string;
  task_id: string | null;
  task_title: string;
  board_id: string | null;
  payload: Record<string, unknown>;
  read_at: string | null;
  created_at: string;
}

export interface NotificationsResponse {
  unread: number;
  results: AppNotification[];
  /** Older rows follow (`?offset=` the rows already loaded). */
  has_more?: boolean;
}

export interface FileFolder {
  id: string;
  name: string;
  parent_id: string | null;
  sort_order: number;
  children?: FileFolder[];
}

/** "scanning": the bytes are sent and the server is checking them for viruses. */
export type UploadQueueStatus = "queued" | "uploading" | "scanning" | "done" | "failed";

/** One file in the upload modal's queue (client-side state only). */
export interface UploadQueueItem {
  key: number;
  file: File;
  /** Display name sent to the API; defaults to the file's own name. */
  name: string;
  status: UploadQueueStatus;
  /** Localized failure message when status is "failed". */
  error: string;
  /** False when retrying can't help (e.g. the file exceeds the size limit). */
  retryable: boolean;
  /** Upload progress 0–1 while status is "uploading". */
  progress?: number;
}

export interface CharityFile {
  id: string;
  name: string;
  folder_id: string | null;
  folder_name: string;
  consent_missing: boolean;
  /** A per-viewer `/private-files/…` link: it expires after 15–30 minutes, so an old one is replaced before opening
   * (`usePrivateFileOpen`). */
  download_url: string;
  mime_type: string;
  size: number | null;
  tags: string[];
  expires_at: string | null;
  is_sensitive: boolean;
  note: string;
  task_id: string | null;
  volunteer_id: string | null;
  beneficiary_id: string | null;
  uploaded_by_name: string;
  created_at: string;
}

/** What the folder tree's menu asks for. */
export type FolderTreeAction = { type: "create-child" | "rename" | "delete"; folder: FileFolder };

export interface CharityFileList {
  count: number;
  results: CharityFile[];
}
