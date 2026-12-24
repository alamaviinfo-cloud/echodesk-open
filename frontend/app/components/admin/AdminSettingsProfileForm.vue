<script setup lang="ts">
import { useCamSaved } from "~/utils/camMoments";
import type { CharityProfile, Membership } from "~/types";
import { settingsLabelKey } from "~/utils/settingsDirectory";

// The address and the contact person of the organization.
const props = defineProps<{ readonly: boolean; charityId: string }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();

const form = reactive({
  city: "", postcode: "", country: "",
  contact_person_id: "", contact_title: "",
});
const members = ref<Membership[]>([]);
const loading = ref(true);
const loadFailed = ref(false);
const saving = ref(false);
const { saved, flash } = useCamSaved();

const memberOptions = computed(() =>
  members.value.map((m) => ({ value: m.user_id, label: `${m.user_name} (${m.user_email})` })),
);

function fill(p: CharityProfile) {
  Object.assign(form, {
    city: p.city, postcode: p.postcode, country: p.country,
    contact_person_id: p.contact_person.user_id || "", contact_title: p.contact_person.title,
  });
}

async function load() {
  loading.value = true;
  const [profile, people] = await Promise.allSettled([
    api.get<CharityProfile>(`/charities/${props.charityId}/profile`),
    api.get<Membership[]>(`/charities/${props.charityId}/members`),
  ]);
  // A failed load must never leave a blank form whose Save would wipe the real values.
  loadFailed.value = profile.status === "rejected";
  if (profile.status === "fulfilled") fill(profile.value);
  // Members only feed the person picker; without them the picker is just empty.
  members.value = people.status === "fulfilled" ? people.value : [];
  loading.value = false;
}
onMounted(load);

async function save() {
  if (props.readonly) return;
  saving.value = true;
  try {
    const payload: Record<string, string> = { ...form };
    if (!payload.contact_person_id) delete payload.contact_person_id;
    fill(await api.patch<CharityProfile>(`/charities/${props.charityId}/profile`, payload));
    toast.success(t("settings.profileSaved"));
    flash();
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiCard class="p-5 sm:p-6">
    <h2 class="mb-5 font-semibold">{{ t(settingsLabelKey("profile")) }}</h2>
    <UiSkeletonList v-if="loading" :rows="3" />
    <UiErrorState v-else-if="loadFailed" compact @retry="load" />
    <form v-else class="space-y-4" data-testid="settings-profile-form" @submit.prevent="save">
      <fieldset :disabled="readonly" class="space-y-4">
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <UiFormField :label="t('settings.city')"><UiInput v-model="form.city" /></UiFormField>
          <UiFormField :label="t('settings.postcode')"><UiInput v-model="form.postcode" /></UiFormField>
          <UiFormField :label="t('settings.country')"><UiInput v-model="form.country" /></UiFormField>
        </div>
        <div class="border-t pt-4">
          <h3 class="mb-3 text-sm font-medium">{{ t("settings.contactPerson") }}</h3>
          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <UiFormField :label="t('settings.person')">
              <UiSelect v-model="form.contact_person_id" :options="memberOptions" :placeholder="t('settings.selectMember')" :disabled="readonly" />
            </UiFormField>
            <UiFormField :label="t('settings.personTitle')">
              <UiInput v-model="form.contact_title" />
            </UiFormField>
          </div>
        </div>
      </fieldset>
      <div v-if="!readonly" class="flex justify-end">
        <UiButton :saved="saved" :loading="saving" type="submit" data-testid="settings-profile-save">{{ t("common.save") }}</UiButton>
      </div>
    </form>
  </UiCard>
</template>
