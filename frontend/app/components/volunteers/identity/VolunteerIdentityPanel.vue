<script setup lang="ts">
import { onMounted } from "vue";
import { useVolunteerIdentity } from "~/composables/useVolunteerIdentity";

/** The volunteer page's identity tab: the staff-verified age. */
const props = defineProps<{ charityId: string; volunteerId: string; canChangeStatus?: boolean }>();
/** `end-record`: the age card asks the page to set the record inactive (a verified date under 18). */
const emit = defineEmits<{ "end-record": [] }>();

const { t } = useI18n();
const identity = useVolunteerIdentity(() => props.charityId, () => props.volunteerId);

onMounted(() => void identity.load());
</script>

<template>
  <div class="space-y-4" data-testid="volunteer-identity">
    <div v-if="identity.state.value === 'loading' || identity.state.value === 'idle'" class="space-y-4" aria-busy="true">
      <UiSkeleton class="h-32 w-full rounded-xl" />
      <UiSkeleton class="h-24 w-full rounded-xl" />
    </div>
    <UiErrorState v-else-if="identity.state.value === 'error'" :message="identity.error.value || t('errors.generic')" @retry="identity.load()" />
    <template v-else-if="identity.age.value">
      <VolunteerAgeCard :identity="identity" :can-end-record="canChangeStatus" @end-record="emit('end-record')" />
    </template>
  </div>
</template>
