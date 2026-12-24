/**
 * Permissions the role editor's simple layer (no access / sees / manages) never switches on by itself: sensitive
 * personal data, bulk exports of people lists, and the organization's own controls (roles, members, settings, undo).
 * They are granted only one by one in the sensitive list of the detailed layer.
 */
export const SENSITIVE_PERMISSIONS: readonly string[] = [
  // Sensitive personal data (ID numbers, health, risk, date of birth checks)
  "beneficiaries.view_sensitive",
  "files.view_sensitive",
  "surveys.view_sensitive",
  "assessments.view_sensitive",
  "assessments.view_health",
  "assessments.view_identity",
  "assessments.view_protection",
  "orphans.health",
  "orphans.identity",
  "orphans.protection",
  "volunteers.view_sensitive",
  "volunteers.view_risk",
  "volunteers.verify_dob",
  // Whole lists of people out of the system
  "beneficiaries.export",
  "volunteers.export",
  "assessments.export_sensitive",
  "orphans.export",
  // Who may do what
  "roles.view",
  "roles.create",
  "roles.edit",
  "roles.delete",
  "roles.assign",
  // The organization itself
  "charity.edit",
  // The team
  "members.invite",
  "members.manage",
  "members.remove",
  // Undoing others' changes
  "history.revert",
];

const SENSITIVE = new Set(SENSITIVE_PERMISSIONS);

export function isSensitivePermission(codename: string): boolean {
  return SENSITIVE.has(codename);
}
