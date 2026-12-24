<script setup lang="ts">
import { Mail, Lock } from "lucide-vue-next";

definePageMeta({ layout: "auth", middleware: "guest" });

const { t } = useI18n();
const route = useRoute();
const auth = useAuth();
const toast = useToast();

const email = ref("");
const password = ref("");
const loading = ref(false);
const error = ref("");

function redirectQuery() {
  const redirect = route.query.redirect;
  return typeof redirect === "string" ? { redirect } : undefined;
}

async function goOn() {
  const query = redirectQuery();
  await navigateTo(query ? { path: "/auth/select-charity", query } : "/auth/select-charity");
}

async function goToTwoFactor() {
  await navigateTo({ path: "/auth/two-factor", query: redirectQuery() });
}

async function handleLogin() {
  error.value = "";
  loading.value = true;
  try {
    const success = await auth.login(email.value, password.value);
    if (success) {
      await goOn();
    } else if (auth.twoFactorTicket?.value) {
      await goToTwoFactor();
    } else {
      error.value = auth.loginError.value === "rate_limited" ? t("auth.tooManyAttempts") : t("auth.invalidCredentials");
    }
  } catch {
    toast.error(t("errors.network"));
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="w-full max-w-sm">
    <UiCard class="p-6 sm:p-8">
      <div class="cam-auth-head">
        <h1 class="cam-auth-title">{{ t("auth.loginTitle") }}</h1>
        <p class="cam-auth-lede">{{ t("auth.loginSubtitle") }}</p>
      </div>

      <form class="space-y-5" @submit.prevent="handleLogin">
        <UiFormField :label="t('auth.email')">
          <div class="relative group">
            <Mail class="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500 transition-colors group-focus-within:text-primary-600" aria-hidden="true" />
            <UiInput
              v-model="email"
              type="email"
              autocomplete="username"
              inputmode="email"
              required
              autofocus
              class="pl-10"
            />
          </div>
        </UiFormField>

        <UiFormField :label="t('auth.password')" :error="error">
          <div class="relative group">
            <Lock class="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500 transition-colors group-focus-within:text-primary-600" aria-hidden="true" />
            <UiInput
              v-model="password"
              type="password"
              autocomplete="current-password"
              required
              class="pl-10"
            />
          </div>
        </UiFormField>

        <div class="-mt-2 text-right">
          <NuxtLink
            to="/auth/forgot-password"
            class="inline-flex items-center text-sm font-medium text-primary-700 hover:underline [@media(pointer:coarse)]:min-h-[44px]"
            data-testid="forgot-password-link"
          >
            {{ t("auth.forgotPassword") }}
          </NuxtLink>
        </div>

        <UiButton class="w-full" size="lg" :loading="loading" type="submit">
          {{ t("auth.login") }}
        </UiButton>
      </form>
    </UiCard>
  </div>
</template>
