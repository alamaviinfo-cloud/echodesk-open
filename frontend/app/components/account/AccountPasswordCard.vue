<script setup lang="ts">
import { KeyRound } from "lucide-vue-next";
import type { AuthTokens } from "~/types/account";

// A new password signs the account out everywhere; this session goes on with the token pair the
// server returns (without storing it, the next request would sign this person out too).
const { t } = useI18n();
const api = useApi();
const auth = useAuth();
const toast = useToast();

const form = reactive({ current: "", next: "", confirm: "" });
const saving = ref(false);
const error = ref("");

const mismatch = computed(() => form.confirm.length > 0 && form.next !== form.confirm);
const canSubmit = computed(() => form.current && form.next.length >= 8 && form.next === form.confirm);

async function submit() {
  error.value = "";
  if (!canSubmit.value) return;
  saving.value = true;
  try {
    const tokens = await api.post<AuthTokens | null>("/auth/change-password", { current_password: form.current, new_password: form.next });
    if (tokens?.access_token) auth.setTokens(tokens);
    Object.assign(form, { current: "", next: "", confirm: "" });
    toast.success(t("account.passwordChanged"));
  } catch (err) {
    error.value = api.resolveError(err);
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiCard class="p-6">
    <div class="mb-5 flex items-center gap-3">
      <div class="grid size-9 place-items-center rounded-lg bg-amber-50 text-amber-600" aria-hidden="true">
        <KeyRound class="size-4" :stroke-width="2.5" />
      </div>
      <h2 class="font-semibold">{{ t("account.changePassword") }}</h2>
    </div>
    <form class="space-y-4" @submit.prevent="submit">
      <UiFormField :label="t('account.currentPassword')" required :error="error">
        <UiInput v-model="form.current" type="password" autocomplete="current-password" />
      </UiFormField>
      <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <UiFormField :label="t('account.newPassword')" required :hint="t('account.passwordHint')">
          <UiInput v-model="form.next" type="password" autocomplete="new-password" minlength="8" />
        </UiFormField>
        <UiFormField :label="t('account.confirmPassword')" required :error="mismatch ? t('account.passwordMismatch') : ''">
          <UiInput v-model="form.confirm" type="password" autocomplete="new-password" />
        </UiFormField>
      </div>
      <div class="flex justify-end">
        <UiButton type="submit" :loading="saving" :disabled="!canSubmit">{{ t("account.updatePassword") }}</UiButton>
      </div>
    </form>
  </UiCard>
</template>
