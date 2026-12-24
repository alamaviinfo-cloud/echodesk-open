<script setup lang="ts">
import { computed, nextTick, ref } from "vue";
import { HandHelping } from "lucide-vue-next";
import FormPage from "~/components/FormPage.vue";
import VolunteerNewIdentity from "~/components/volunteers/new/VolunteerNewIdentity.vue";
import VolunteerNewAvailability from "~/components/volunteers/new/VolunteerNewAvailability.vue";
import VolunteerNewMotivation from "~/components/volunteers/new/VolunteerNewMotivation.vue";
import { emptyVolunteerForm, useVolunteerNewForm, VOLUNTEER_DRAFT_EXCLUDED } from "~/composables/useVolunteerNewForm";
import { camAnnounce } from "~/composables/useCamEcho";
import { applyDraft, draftOf } from "~/utils/formDraft";

// A new volunteer as a full page: three sections and a draft on this device, without the internal note or the consents.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const charity = useCharity();
const charityId = computed(() => charity.current.value?.id ?? null);
const canCreate = computed(() => charity.hasPermission("volunteers.create"));
const LIST = "/volunteers";

const model = useVolunteerNewForm(() => charityId.value);
const initial = JSON.stringify(emptyVolunteerForm());
const dirty = computed(() => JSON.stringify(model.form) !== initial || model.hasPending.value);
const draftValue = computed(() => draftOf(model.form, VOLUNTEER_DRAFT_EXCLUDED));
const restoreDraft = (value: unknown) => void applyDraft(model.form, value, VOLUNTEER_DRAFT_EXCLUDED);
const formPage = ref<InstanceType<typeof FormPage> | null>(null);

async function submit() {
  const startedIn = charityId.value;
  const saved = await model.save();
  if (!saved) {
    // A date of birth the server refused is marked only after its answer: bring the cursor there too.
    await nextTick();
    formPage.value?.focusFirstInvalid();
    return;
  }
  if (charityId.value !== startedIn) return;
  camAnnounce(saved.id);
  await formPage.value?.leave(`/volunteers/${saved.id}`);
}
</script>

<template>
  <FormPage
    ref="formPage"
    :title="t('volunteers.newPage.title')"
    :description="t('volunteers.newPage.description')"
    :icon="HandHelping"
    :back-to="LIST"
    :back-label="t('volunteers.title')"
    :cancel-to="LIST"
    :submit-label="t('volunteers.newPage.save')"
    :dirty="dirty"
    :busy="model.saving.value"
    :disabled="!canCreate"
    draft-key="volunteer-new"
    :draft-value="draftValue"
    @submit="submit"
    @restore-draft="restoreDraft"
  >
    <VolunteerNewIdentity :model="model" />
    <VolunteerNewAvailability :model="model" />
    <VolunteerNewMotivation :model="model" />
  </FormPage>
</template>
