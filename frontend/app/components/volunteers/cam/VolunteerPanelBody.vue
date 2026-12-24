<script setup lang="ts">
import { computed } from "vue";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import PanelFacts, { type PanelFact } from "~/components/PanelFacts.vue";
import type { Volunteer } from "~/types";
import { familyOfPerson, PEOPLE_KINDS } from "~/utils/peopleKinds";

/** What the volunteer panel shows: state ring and code, contact, type and last activity. */
const props = defineProps<{ volunteer: Volunteer }>();

const { t } = useI18n();
const fmt = useFormat();
const kind = PEOPLE_KINDS.volunteer;

const facts = computed<PanelFact[]>(() => {
  const v = props.volunteer;
  const list: PanelFact[] = [];
  if (v.email) list.push({ key: "email", label: t("people.facts.email"), value: v.email });
  if (v.phone) list.push({ key: "phone", label: t("people.facts.phone"), value: v.phone });
  if (v.volunteer_type) list.push({ key: "type", label: t("volunteers.volunteerType"), value: t(`volunteers.type.${v.volunteer_type}`) });
  if (v.last_activity_at) list.push({ key: "activity", label: t("volunteers.lastActivity"), value: fmt.date(v.last_activity_at) });
  return list;
});
</script>

<template>
  <div class="space-y-v2-24" data-testid="volunteer-panel-body">
    <div class="flex flex-wrap items-center gap-x-v2-12 gap-y-v2-4">
      <UiStatusBadge :family="familyOfPerson(kind, volunteer.status)" :label="t(kind.statusLabelKey(volunteer.status))" />
      <span class="text-v2-body-sm tabular-nums text-v2-muted">{{ volunteer.code }}</span>
    </div>
    <PanelFacts :facts="facts" />
  </div>
</template>
