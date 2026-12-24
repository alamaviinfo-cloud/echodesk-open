/** Every permission codename the backend seeds (apps/rbac/management/commands/seed_permissions.py). Update with the seed. */
export const SEEDED_PERMISSIONS: readonly string[] = `assessments.collect assessments.export_sensitive assessments.manage assessments.view assessments.view_health
assessments.view_identity assessments.view_protection assessments.view_sensitive autonotify.manage
autonotify.view beneficiaries.change_status beneficiaries.create beneficiaries.delete beneficiaries.distribute
beneficiaries.edit beneficiaries.export beneficiaries.feedback beneficiaries.import beneficiaries.view
beneficiaries.view_sensitive charity.edit charity.view files.delete files.edit files.upload files.view
files.view_sensitive history.revert history.view_all members.invite members.manage members.remove members.view
orphans.decide orphans.edit orphans.edit_assigned orphans.export orphans.health orphans.identity
orphans.import orphans.program orphans.protection orphans.settings roles.assign roles.create roles.delete
roles.edit roles.view surveys.collect surveys.manage surveys.view surveys.view_sensitive tasks.delete
tasks.manage tasks.manage_boards tasks.view teams.assign_members teams.create teams.delete teams.edit
teams.view volunteers.change_status volunteers.create volunteers.delete volunteers.edit volunteers.export
volunteers.import volunteers.manage_documents volunteers.verify_dob volunteers.view volunteers.view_risk
volunteers.view_sensitive`.split(/\s+/);
