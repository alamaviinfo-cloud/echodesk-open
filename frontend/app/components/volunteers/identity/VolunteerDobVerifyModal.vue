<script setup lang="ts">
import { ref, watch } from "vue";
import type { VolunteerIdentity } from "~/composables/useVolunteerIdentity";
import { todayIso } from "~/utils/date";

/** Verify the date of birth: staff type the date from the document they checked and confirm they checked it. */
const props = defineProps<{ open: boolean; identity: VolunteerIdentity }>();
const emit = defineEmits<{ close: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();

const date = ref("");
const checked = ref(false);
const error = ref("");
const saving = ref(false);
const today = todayIso();

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    date.value = props.identity.age.value?.date_of_birth ?? "";
    checked.value = false;
    error.value = "";
  },
  { immediate: true },
);

async function submit() {
  error.value = "";
  if (!date.value || date.value > today) {
    error.value = t("volunteers.identity.age.dateInvalid");
    return;
  }
  saving.value = true;
  try {
    await props.identity.verifyDob(date.value);
    // Verified, and under 18: not a success — they cannot volunteer here and the record should end.
    if (props.identity.age.value?.age_status === "minor") toast.warning(t("volunteers.identity.age.underMinimumVerified"));
    else toast.success(t("volunteers.identity.age.verified"));
    emit("close");
  } catch (err) {
    error.value = api.resolveError(err);
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" :title="t('volunteers.identity.age.verifyTitle')" :description="t('volunteers.identity.age.verifyIntro')" @close="emit('close')">
    <form class="space-y-4" novalidate data-testid="dob-verify-form" @submit.prevent="submit">
      <UiFormField :label="t('volunteers.identity.age.dateOfBirth')" :error="error" required>
        <UiInput v-model="date" type="date" :max="today" data-testid="dob-verify-date" />
      </UiFormField>
      <label class="flex cursor-pointer items-start gap-3 rounded-lg border border-border p-3 text-sm has-[:checked]:border-primary-300 has-[:checked]:bg-primary-50/50">
        <input v-model="checked" type="checkbox" class="mt-0.5 size-4 rounded border-input accent-primary-600" data-testid="dob-verify-checked" />
        <span>{{ t("volunteers.identity.age.checkedDocument") }}</span>
      </label>
      <div class="flex justify-end gap-2 pt-2">
        <UiButton variant="outline" type="button" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
        <UiButton type="submit" :disabled="!checked || !date" :loading="saving" data-testid="dob-verify-submit">
          {{ t("volunteers.identity.age.verify") }}
        </UiButton>
      </div>
    </form>
  </UiModal>
</template>
