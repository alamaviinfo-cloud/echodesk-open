<script setup lang="ts">
import { ShieldCheck } from "lucide-vue-next";
import type { Volunteer } from "~/types";
import { useFormShellError } from "~/composables/useFormShell";

export interface VolunteerConsentState {
  agreed_code_of_conduct: boolean;
  agreed_data_privacy: boolean;
  agreed_photo_release: boolean;
  agreed_terms: boolean;
  /** How the consents were obtained; recorded so consent stays provable (privacy). */
  consent_channel: string;
}

type ConsentKey = Exclude<keyof VolunteerConsentState, "consent_channel">;

const CHANNELS = ["in_person", "paper", "online_form", "email", "phone", "other"] as const;

const props = defineProps<{
  modelValue: VolunteerConsentState;
  /** The saved volunteer, to show when each consent was recorded. */
  volunteer?: Volunteer | null;
  error?: string;
}>();

const emit = defineEmits<{ "update:modelValue": [value: VolunteerConsentState] }>();

const { t } = useI18n();
const fmt = useFormat();
// On a form page the missing consents count as one field to fix and "Go to the first" reaches them.
const root = ref<HTMLElement | null>(null);
useFormShellError(() => root.value, () => props.error);

const RECORDED_AT: Record<ConsentKey, keyof Volunteer> = {
  agreed_code_of_conduct: "agreed_code_of_conduct_at",
  agreed_data_privacy: "agreed_data_privacy_at",
  agreed_photo_release: "agreed_photo_release_at",
  agreed_terms: "agreed_terms_at",
};

// Staff tick these on the volunteer's behalf, so the wording records that the
// volunteer's consent was obtained rather than speaking as the volunteer.
const ITEMS: Array<{ key: ConsentKey; label: string; required: boolean }> = [
  { key: "agreed_code_of_conduct", label: "volunteers.consentCode", required: true },
  { key: "agreed_data_privacy", label: "volunteers.consentPrivacy", required: true },
  { key: "agreed_terms", label: "volunteers.consentTerms", required: true },
  { key: "agreed_photo_release", label: "volunteers.consentPhoto", required: false },
];

function recordedAt(key: ConsentKey): string | null {
  const value = props.volunteer?.[RECORDED_AT[key]];
  return typeof value === "string" ? value : null;
}

function statusText(key: ConsentKey): string {
  const at = recordedAt(key);
  if (props.modelValue[key] && at) return t("volunteers.consentRecordedOn", { date: fmt.date(at) });
  if (props.modelValue[key]) return t("volunteers.consentWillBeRecorded");
  return "";
}

function toggle(key: ConsentKey, checked: boolean) {
  emit("update:modelValue", { ...props.modelValue, [key]: checked });
}
</script>

<template>
  <fieldset ref="root" class="space-y-3" data-testid="volunteer-consents">
    <legend class="mb-1 flex items-center gap-2 text-sm font-semibold">
      <ShieldCheck class="size-4 text-emerald-600" aria-hidden="true" /> {{ t("volunteers.agreements") }}
    </legend>
    <p class="text-xs text-muted-foreground">{{ t("volunteers.consentIntro") }}</p>
    <label
      v-for="item in ITEMS"
      :key="item.key"
      class="flex cursor-pointer items-start gap-3 rounded-lg border border-border p-3 transition-colors duration-150 hover:border-primary-300 has-[:checked]:border-primary-300 has-[:checked]:bg-primary-50/50"
    >
      <input
        type="checkbox"
        :checked="modelValue[item.key]"
        class="mt-0.5 size-4 rounded border-input accent-primary-600"
        :data-testid="`consent-${item.key}`"
        @change="toggle(item.key, ($event.target as HTMLInputElement).checked)"
      />
      <span class="min-w-0 flex-1">
        <span class="text-sm font-medium">{{ t(item.label) }}</span>
        <span class="ml-1.5 text-xs" :class="item.required ? 'text-red-700' : 'text-muted-foreground'">
          ({{ item.required ? t("common.required") : t("common.optional") }})
        </span>
        <span v-if="statusText(item.key)" class="mt-0.5 block text-xs text-emerald-700">{{ statusText(item.key) }}</span>
      </span>
    </label>
    <UiFormField :label="t('volunteers.consentChannelLabel')" :hint="t('volunteers.consentChannelHint')">
      <select
        :value="modelValue.consent_channel"
        class="ui-select"
        data-testid="consent-channel"
        @change="emit('update:modelValue', { ...modelValue, consent_channel: ($event.target as HTMLSelectElement).value })"
      >
        <option value="">{{ t("common.selectPlaceholder") }}</option>
        <option v-for="channel in CHANNELS" :key="channel" :value="channel">{{ t(`volunteers.consentChannels.${channel}`) }}</option>
      </select>
    </UiFormField>
    <p v-if="error" class="text-xs font-medium text-destructive" role="alert">{{ error }}</p>
  </fieldset>
</template>
