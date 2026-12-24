<script setup lang="ts">
import type { Team, Volunteer, VolunteerRole, VolunteerStatusLogEntry } from "~/types";
import type { FieldSaver } from "~/composables/useRecordFieldSave";
import VolunteerTimeline from "~/components/volunteers/VolunteerTimeline.vue";

/** The panels of a volunteer's page, one per tab (profile, identity, tasks, history). */
defineProps<{
  tab: string;
  charityId: string;
  volunteer: Volunteer;
  canEdit: boolean;
  canChangeStatus: boolean;
  roles: VolunteerRole[];
  teams: Team[];
  statusLog: VolunteerStatusLogEntry[];
  /** The page's in-place save of one fact (summary tab). */
  saveField?: FieldSaver;
}>();
const emit = defineEmits<{ updated: [volunteer: Volunteer]; reload: []; "end-record": [] }>();
</script>

<template>
  <template v-if="tab === 'profile'">
    <RecordApplications class="mb-4" :charity-id="charityId" kind="volunteer" :record-id="volunteer.id" />
    <VolunteerProfileTab
      :charity-id="charityId"
      :volunteer="volunteer"
      :can-edit="canEdit"
      :roles="roles"
      :teams="teams"
      :save-field="saveField"
      @updated="emit('updated', $event)"
    />
  </template>

  <VolunteerIdentityPanel
    v-else-if="tab === 'identity'"
    :charity-id="charityId"
    :volunteer-id="volunteer.id"
    :can-change-status="canChangeStatus"
    @end-record="emit('end-record')"
  />

  <VolunteerTasks v-else-if="tab === 'tasks'" :charity-id="charityId" :volunteer-id="volunteer.id" />

  <VolunteerTimeline v-else-if="tab === 'history'" :volunteer="volunteer" :status-log="statusLog" @changed="emit('reload')" />
</template>
