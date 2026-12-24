<script setup lang="ts">
import { Lock, UserRound } from "lucide-vue-next";

// Account creation for an invited person who has no account yet. The e-mail is
// fixed by the invitation (the link itself is the credential), so only name and
// password are asked here.
defineProps<{ loading: boolean; error: string; emailHint: string }>();
const emit = defineEmits<{ submit: [payload: { first_name: string; last_name: string; password: string }] }>();

const { t } = useI18n();
const form = reactive({ first_name: "", last_name: "", password: "", confirm: "" });
const mismatch = computed(() => form.confirm.length > 0 && form.password !== form.confirm);
const canSubmit = computed(() => form.first_name.trim() && form.password.length >= 8 && form.password === form.confirm);

function submit() {
  if (!canSubmit.value) return;
  emit("submit", { first_name: form.first_name.trim(), last_name: form.last_name.trim(), password: form.password });
}
</script>

<template>
  <form class="space-y-4" data-testid="invite-register" @submit.prevent="submit">
    <p class="text-sm text-slate-700">{{ t("invite.registerIntro", { email: emailHint }) }}</p>
    <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
      <UiFormField :label="t('account.firstName')" required>
        <div class="relative">
          <UserRound class="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" aria-hidden="true" />
          <UiInput v-model="form.first_name" autocomplete="given-name" class="pl-10" />
        </div>
      </UiFormField>
      <UiFormField :label="t('account.lastName')">
        <UiInput v-model="form.last_name" autocomplete="family-name" />
      </UiFormField>
    </div>
    <UiFormField :label="t('account.newPassword')" required :hint="t('account.passwordHint')" :error="error">
      <div class="relative">
        <Lock class="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" aria-hidden="true" />
        <UiInput v-model="form.password" type="password" autocomplete="new-password" minlength="8" class="pl-10" />
      </div>
    </UiFormField>
    <UiFormField :label="t('account.confirmPassword')" required :error="mismatch ? t('account.passwordMismatch') : ''">
      <UiInput v-model="form.confirm" type="password" autocomplete="new-password" />
    </UiFormField>
    <UiButton type="submit" class="w-full" :loading="loading" :disabled="!canSubmit">{{ t("invite.createAndJoin") }}</UiButton>
  </form>
</template>
