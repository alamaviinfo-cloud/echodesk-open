import type { Membership, Role, Team, VolunteerListItem } from "~/types";

export interface TeamGroupMember {
  membership: Membership;
  is_lead: boolean;
  role: string;
}

export interface TeamGroup {
  /** null for the "no team" bucket. */
  team: Team | null;
  members: TeamGroupMember[];
  volunteers: VolunteerListItem[];
}

const byName = (a: string, b: string) => a.localeCompare(b);

/**
 * Members (and volunteers who fit a team) folded into team buckets: teams with
 * people first, then empty teams, then members without a team. Leads lead.
 */
export function groupMembersByTeam(
  members: readonly Membership[],
  teams: readonly Team[],
  volunteers: readonly VolunteerListItem[],
): TeamGroup[] {
  const byTeam = new Map<string, TeamGroup>(teams.map((team) => [team.id, { team, members: [], volunteers: [] }]));
  const bySlug = new Map<string, TeamGroup>(teams.map((team) => [team.slug, byTeam.get(team.id)!]));
  const unassigned: TeamGroup = { team: null, members: [], volunteers: [] };

  for (const m of members) {
    if (m.teams.length === 0) {
      unassigned.members.push({ membership: m, is_lead: false, role: "" });
      continue;
    }
    for (const tm of m.teams) {
      byTeam.get(tm.id)?.members.push({ membership: m, is_lead: tm.is_lead, role: tm.role });
    }
  }
  for (const v of volunteers) {
    for (const slug of v.team_slugs ?? []) bySlug.get(slug)?.volunteers.push(v);
  }

  for (const group of byTeam.values()) {
    group.members.sort((a, b) => (a.is_lead !== b.is_lead ? (a.is_lead ? -1 : 1) : byName(a.membership.user_name, b.membership.user_name)));
    group.volunteers.sort((a, b) => byName(a.full_name, b.full_name));
  }
  unassigned.members.sort((a, b) => byName(a.membership.user_name, b.membership.user_name));

  const groups = teams.map((team) => byTeam.get(team.id)!);
  const populated = groups.filter((g) => g.members.length > 0 || g.volunteers.length > 0);
  const empty = groups.filter((g) => g.members.length === 0 && g.volunteers.length === 0);
  return [...populated, ...empty, ...(unassigned.members.length ? [unassigned] : [])];
}

/** Highest hierarchy level among a member's roles (-1 without roles). */
export function memberLevel(member: Pick<Membership, "roles" | "role_ids">, roles: readonly Role[]): number {
  const held = roles.filter((r) => (member.role_ids?.length ? member.role_ids.includes(r.id) : member.roles.includes(r.name)));
  return held.reduce((max, r) => Math.max(max, r.hierarchy_level), -1);
}

/**
 * Mirrors the backend rule: the owner can act on anyone but themselves and
 * other owners; everyone else only on members strictly below their own level.
 */
export function canActOn(target: Membership, me: Membership | null, roles: readonly Role[]): boolean {
  if (!me || target.is_owner || target.id === me.id) return false;
  if (me.is_owner) return true;
  return memberLevel(target, roles) < memberLevel(me, roles);
}

/** The level a person may hand out roles below (owners: any role). */
export function grantableLevel(me: Membership | null, roles: readonly Role[]): number {
  if (!me) return -1;
  return me.is_owner ? Number.POSITIVE_INFINITY : memberLevel(me, roles);
}
