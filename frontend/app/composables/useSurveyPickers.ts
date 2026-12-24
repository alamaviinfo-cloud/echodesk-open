import { ref } from "vue";
import type { Membership, Role, Team } from "~/types";
import { roleDisplayName } from "~/utils/permissions";

export interface PickOption {
  value: string;
  label: string;
}

/**
 * Choices for a survey's settings: roles and teams (internal audience) and active staff (collectors). Each list loads
 * once; a failed list is simply empty (the setting stays as it was).
 */
export function useSurveyPickers() {
  const api = useApi();
  const charity = useCharity();
  const { t } = useI18n();
  const roles = ref<PickOption[]>([]);
  const teams = ref<PickOption[]>([]);
  const members = ref<PickOption[]>([]);
  const org = () => charity.current.value?.id ?? "";

  async function loadPeople() {
    const [roleList, teamList, memberList] = await Promise.all([
      api.get<Role[]>(`/rbac/charities/${org()}/roles`).catch(() => [] as Role[]),
      api.get<Team[]>(`/charities/${org()}/teams`).catch(() => [] as Team[]),
      api.get<Membership[]>(`/charities/${org()}/members`).catch(() => [] as Membership[]),
    ]);
    roles.value = roleList.map((r) => ({ value: r.id, label: roleDisplayName(r.name, t, r.is_system) }));
    teams.value = teamList.map((team) => ({ value: team.id, label: team.name }));
    members.value = memberList
      .filter((m) => m.status === "active")
      .map((m) => ({ value: m.user_id, label: m.user_name || m.user_email }));
  }

  return { roles, teams, members, loadPeople };
}
