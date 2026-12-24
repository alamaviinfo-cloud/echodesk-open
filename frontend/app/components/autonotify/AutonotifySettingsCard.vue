<script setup lang="ts">
import { useId } from "vue";
import type { AutoNotifySettings, AutoNotifySettingsInput } from "~/types/autonotify";
import { useAutoNotifyApi } from "~/composables/useAutoNotify";

/**
 * The organization's sending rules for reminders and announcements: quiet hours, the daily limit, the sender's name
 * and the reply address. The time zone is the organization's (general settings). Transactional e-mails ignore all but the
 * sender and reply address.
 */
const props = defineProps<{ charityId: string; canManage: boolean }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const client = useAutoNotifyApi(props.charityId);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const saved = ref<AutoNotifySettings | null>(null);
const form = ref<AutoNotifySettingsInput>({ quiet_hours_enabled: true, quiet_start: "21:00", quiet_end: "09:00", daily_cap: 1000, sender_name: "", reply_to: "" });
const saving = ref(false);
const quietId = useId();
const quietHintId = useId();

// Mirrors the server: 1–100 000 a day; a sender name of letters, digits, spaces and . , & ' ( ) - only (the mailer's
// `is_safe_sender_label`), at most 80; a plain reply address (the server also refuses the platform's own domains).
const SENDER_NAME = /^[\p{L}\p{M}\p{Nd}\s.,&'()-]*$/u;
const problems = computed(() => ({
  daily_cap: Number.isInteger(form.value.daily_cap) && form.value.daily_cap >= 1 && form.value.daily_cap <= 100_000 ? "" : t("autonotify.ui.settings.capRange"),
  sender_name: !SENDER_NAME.test(form.value.sender_name) ? t("autonotify.ui.settings.senderInvalid")
    : form.value.sender_name.trim().length > 80 ? t("autonotify.ui.settings.senderTooLong") : "",
  reply_to: form.value.reply_to && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.value.reply_to.trim()) ? t("autonotify.ui.settings.replyToInvalid") : "",
}));
const valid = computed(() => Object.values(problems.value).every((message) => !message));

function fill(settings: AutoNotifySettings) {
  saved.value = settings;
  const { quiet_hours_enabled, quiet_start, quiet_end, daily_cap, sender_name, reply_to } = settings;
  form.value = { quiet_hours_enabled, quiet_start, quiet_end, daily_cap, sender_name, reply_to };
}

async function load() {
  state.value = "loading";
  try {
    fill(await client.getSettings());
    state.value = "ready";
  } catch (err) {
    error.value = api.resolveError(err);
    state.value = "error";
  }
}

async function save() {
  if (!valid.value) return;
  saving.value = true;
  try {
    fill(await client.saveSettings({ ...form.value, sender_name: form.value.sender_name.trim(), reply_to: form.value.reply_to.trim() }));
    toast.success(t("autonotify.ui.saved.settings"));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}

onMounted(() => void load());
</script>

<template>
  <UiCard class="p-v2-16 sm:p-v2-24" data-testid="autonotify-settings">
    <UiSkeletonList v-if="state === 'loading'" variant="list" :rows="3" />
    <UiErrorState v-else-if="state === 'error'" compact :message="error" @retry="load" />
    <form v-else-if="saved" class="space-y-v2-24" @submit.prevent="save">
      <UiSection :title="t('autonotify.ui.settings.quietTitle')" :description="t('autonotify.ui.settings.quietDescription')" flush>
        <label class="flex cursor-pointer items-start gap-v2-12">
          <UiSwitch :checked="form.quiet_hours_enabled" :disabled="!canManage" :labelledby="quietId" :describedby="quietHintId" testid="autonotify-quiet-switch" @change="form.quiet_hours_enabled = ($event.target as HTMLInputElement).checked" />
          <span>
            <span :id="quietId" class="block text-v2-body font-v2-strong text-v2-strong">{{ t("autonotify.ui.settings.quietSwitch") }}</span>
            <span :id="quietHintId" class="block text-v2-body-sm text-v2-muted">{{ t("autonotify.ui.settings.quietHint") }}</span>
          </span>
        </label>
        <div v-if="form.quiet_hours_enabled" class="mt-v2-16 grid gap-v2-16 sm:grid-cols-2">
          <UiFormField :label="t('autonotify.ui.settings.quietStart')">
            <UiInput v-model="form.quiet_start" type="time" :disabled="!canManage" data-testid="autonotify-quiet-start" />
          </UiFormField>
          <UiFormField :label="t('autonotify.ui.settings.quietEnd')">
            <UiInput v-model="form.quiet_end" type="time" :disabled="!canManage" data-testid="autonotify-quiet-end" />
          </UiFormField>
        </div>
      </UiSection>
      <UiSection :title="t('autonotify.ui.settings.capTitle')" :description="t('autonotify.ui.settings.capDescription')">
        <UiFormField :label="t('autonotify.ui.settings.cap')" :error="problems.daily_cap" class="max-w-xs">
          <UiInput :model-value="form.daily_cap" type="number" min="1" max="100000" step="1" :disabled="!canManage" data-testid="autonotify-cap" @update:model-value="(value: string) => (form.daily_cap = Number(value))" />
        </UiFormField>
      </UiSection>
      <UiSection :title="t('autonotify.ui.settings.senderTitle')" :description="t('autonotify.ui.settings.senderDescription')">
        <div class="grid gap-v2-16 sm:grid-cols-2">
          <UiFormField :label="t('autonotify.ui.settings.senderName')" :hint="t('autonotify.ui.settings.senderNameHint')" :error="problems.sender_name">
            <UiInput v-model="form.sender_name" maxlength="80" :disabled="!canManage" data-testid="autonotify-sender-name" />
          </UiFormField>
          <UiFormField :label="t('autonotify.ui.settings.replyTo')" :hint="t('autonotify.ui.settings.replyToHint')" :error="problems.reply_to">
            <UiInput v-model="form.reply_to" type="email" :disabled="!canManage" data-testid="autonotify-reply-to" />
          </UiFormField>
        </div>
      </UiSection>
      <dl class="grid gap-v2-8 text-v2-body-sm sm:grid-cols-2" data-testid="autonotify-facts">
        <div><dt class="text-v2-muted">{{ t("autonotify.ui.settings.timezone") }}</dt><dd class="text-v2-text">{{ saved.timezone }}</dd></div>
      </dl>
      <p class="text-v2-caption text-v2-muted">{{ t("autonotify.ui.settings.retention", { days: saved.retention_days }) }}</p>
      <div v-if="canManage" class="flex justify-end">
        <UiButton type="submit" :loading="saving" :disabled="!valid" data-testid="autonotify-settings-save">{{ t("common.save") }}</UiButton>
      </div>
    </form>
  </UiCard>
</template>
