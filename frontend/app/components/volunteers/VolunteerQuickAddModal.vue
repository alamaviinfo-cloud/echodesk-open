<script setup lang="ts">
import { Info } from "lucide-vue-next";
import type { Volunteer } from "~/types";

const props = defineProps<{ open: boolean; charityId: string }>();

const emit = defineEmits<{ close: []; saved: [volunteer: Volunteer] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();

const saving = ref(false);
const submitted = ref(false);
const draft = reactive({ first_name: "", last_name: "", email: "", phone: "" });

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const errors = computed(() => ({
  first_name: draft.first_name.trim() ? "" : t("volunteers.errors.firstNameRequired"),
  last_name: draft.last_name.trim() ? "" : t("volunteers.errors.lastNameRequired"),
  email: !draft.email.trim()
    ? t("volunteers.errors.emailRequired")
    : EMAIL_RE.test(draft.email.trim()) ? "" : t("volunteers.errors.emailInvalid"),
}));

const isValid = computed(() => Object.values(errors.value).every((e) => !e));

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    Object.assign(draft, { first_name: "", last_name: "", email: "", phone: "" });
    submitted.value = false;
  },
);

async function submit() {
  submitted.value = true;
  if (!isValid.value || saving.value) return;
  saving.value = true;
  try {
    // No consents are recorded here, so the volunteer starts as an applicant
    // ("applied", the backend default) until the full form captures them.
    const volunteer = await api.post<Volunteer>(`/charities/${props.charityId}/volunteers`, {
      first_name: draft.first_name.trim(),
      last_name: draft.last_name.trim(),
      email: draft.email.trim(),
      phone: draft.phone.trim(),
      volunteer_type: "continuous",
    });
    toast.success(t("volunteers.quickAddSaved"));
    emit("saved", volunteer);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" :title="t('volunteers.quickAdd')" @close="emit('close')">
    <form class="space-y-4" novalidate @submit.prevent="submit">
      <p class="text-sm text-muted-foreground">{{ t("volunteers.quickAddHint") }}</p>
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <UiFormField :label="t('volunteers.firstName')" required :error="submitted ? errors.first_name : ''">
          <UiInput v-model="draft.first_name" autocomplete="given-name" />
        </UiFormField>
        <UiFormField :label="t('volunteers.lastName')" required :error="submitted ? errors.last_name : ''">
          <UiInput v-model="draft.last_name" autocomplete="family-name" />
        </UiFormField>
      </div>
      <UiFormField :label="t('volunteers.email')" required :error="submitted ? errors.email : ''">
        <UiInput v-model="draft.email" type="email" autocomplete="email" />
      </UiFormField>
      <UiFormField :label="t('volunteers.phone')">
        <UiInput v-model="draft.phone" type="tel" autocomplete="tel" />
      </UiFormField>
      <p class="flex items-start gap-2 rounded-lg bg-sky-50 px-3 py-2 text-xs text-sky-900">
        <Info class="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
        {{ t("volunteers.quickAddPendingHint") }}
      </p>
      <div class="flex justify-end gap-2 pt-1">
        <UiButton variant="outline" type="button" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
        <UiButton type="submit" :loading="saving" data-testid="quick-add-save">{{ t("volunteers.quickAddSave") }}</UiButton>
      </div>
    </form>
  </UiModal>
</template>
