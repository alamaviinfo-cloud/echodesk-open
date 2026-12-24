<script setup lang="ts">
import { Lock } from "lucide-vue-next";

// Opened from the password reset e-mail: /auth/reset-password?token=…
definePageMeta({ layout: "auth", middleware: "guest" });

const MIN_PASSWORD_LENGTH = 8;
const INVALID_TOKEN = "error.auth.reset_token_invalid";

const { t } = useI18n();
const api = useApi();
const route = useRoute();
usePageTitle(computed(() => t("auth.reset.title")));
// Done = full drop, an expired link = struck ring (it is over).

const token = typeof route.query.token === "string" ? route.query.token : "";
const state = ref<"form" | "done" | "invalid">(token ? "form" : "invalid");
const password = ref("");
const confirmation = ref("");
const passwordError = ref("");
const confirmationError = ref("");
const saving = ref(false);

function validate(): boolean {
  passwordError.value = password.value.length < MIN_PASSWORD_LENGTH ? t("auth.reset.tooShort") : "";
  confirmationError.value = !passwordError.value && password.value !== confirmation.value ? t("auth.reset.mismatch") : "";
  return !passwordError.value && !confirmationError.value;
}

async function submit() {
  if (!validate()) return;
  saving.value = true;
  try {
    await api.post("/auth/password-reset/confirm", { token, password: password.value });
    state.value = "done";
  } catch (err) {
    if ((err as { detail?: unknown }).detail === INVALID_TOKEN) state.value = "invalid";
    else passwordError.value = api.resolveError(err);
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <div class="w-full max-w-sm">
    <UiCard class="p-6 sm:p-8">
      <div v-if="state === 'done'" class="cam-auth-state" role="status" data-testid="reset-done">
        <UiStatusRing family="done" class="cam-auth-ring cam-state--done" />
        <h1 class="cam-auth-title">{{ t("auth.reset.doneTitle") }}</h1>
        <p class="cam-auth-lede">{{ t("auth.reset.doneBody") }}</p>
        <UiButton class="mt-6 w-full" size="lg" @click="navigateTo('/auth/login')">{{ t("auth.reset.goToLogin") }}</UiButton>
      </div>

      <div v-else-if="state === 'invalid'" class="cam-auth-state" data-testid="reset-invalid">
        <UiStatusRing family="closed" class="cam-auth-ring cam-state--closed" />
        <h1 class="cam-auth-title">{{ t("auth.reset.invalidTitle") }}</h1>
        <p class="cam-auth-lede">{{ t("auth.reset.invalidBody") }}</p>
        <UiButton class="mt-6 w-full" @click="navigateTo('/auth/forgot-password')">{{ t("auth.reset.requestNew") }}</UiButton>
      </div>

      <template v-else>
        <div class="cam-auth-head">
          <h1 class="cam-auth-title">{{ t("auth.reset.title") }}</h1>
          <p class="cam-auth-lede">{{ t("auth.reset.subtitle") }}</p>
        </div>
        <form class="space-y-5" novalidate data-testid="reset-form" @submit.prevent="submit">
          <UiFormField :label="t('auth.reset.newPassword')" :error="passwordError" required>
            <div class="relative">
              <Lock class="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" aria-hidden="true" />
              <UiInput v-model="password" type="password" autocomplete="new-password" required autofocus class="pl-10" />
            </div>
          </UiFormField>
          <UiFormField :label="t('auth.reset.confirmPassword')" :error="confirmationError" required>
            <div class="relative">
              <Lock class="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" aria-hidden="true" />
              <UiInput v-model="confirmation" type="password" autocomplete="new-password" required class="pl-10" />
            </div>
          </UiFormField>
          <UiButton class="w-full" size="lg" type="submit" :loading="saving">{{ t("auth.reset.submit") }}</UiButton>
        </form>
      </template>
    </UiCard>
  </div>
</template>
