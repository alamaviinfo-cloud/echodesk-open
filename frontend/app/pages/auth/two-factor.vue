<script setup lang="ts">
import { ShieldCheck } from "lucide-vue-next";
import { normalizeTwoFactorCode } from "~/utils/twoFactorCode";

// Second sign-in step for accounts with an authenticator app.
definePageMeta({ layout: "auth", middleware: "guest" });

const { t } = useI18n();
const route = useRoute();
const auth = useAuth();
const api = useApi();
usePageTitle(computed(() => t("account.twoFactor.loginTitle")));

const code = ref("");
const useRecovery = ref(false);
const loading = ref(false);
const error = ref("");

onMounted(() => {
  // No pending sign-in (opened directly, or the 5-minute ticket was used up): start over.
  if (!auth.restoreTwoFactorTicket()) void navigateTo("/auth/login", { replace: true });
});

/** Same places a password sign-in goes. */
function nextRoute() {
  const redirect = route.query.redirect;
  if (typeof redirect !== "string") return "/auth/select-charity";
  // An invitation page finishes the sign-in itself.
  if (redirect.startsWith("/invite/")) return redirect;
  return { path: "/auth/select-charity", query: { redirect } };
}

function errorText(result: string): string {
  if (result === "rate_limited") return t("auth.tooManyAttempts");
  return api.resolveError({ detail: result });
}

async function submit() {
  error.value = "";
  const value = normalizeTwoFactorCode(code.value);
  if (!value) return;
  loading.value = true;
  try {
    const result = await auth.completeTwoFactor(value);
    if (result === null) {
      await navigateTo(nextRoute());
      return;
    }
    error.value = errorText(result);
    if (result === "error.auth.two_factor_ticket_invalid") await navigateTo("/auth/login");
  } catch {
    error.value = t("errors.network");
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="w-full max-w-sm">
    <UiCard class="p-6 sm:p-8">
      <div class="mb-6 text-center">
        <div class="mx-auto mb-4 grid size-12 place-items-center rounded-xl bg-primary-50 text-primary-700">
          <ShieldCheck class="size-6" aria-hidden="true" />
        </div>
        <h1 class="text-2xl font-bold tracking-tight">{{ t("account.twoFactor.loginTitle") }}</h1>
        <p class="mt-2 text-sm text-muted-foreground">
          {{ useRecovery ? t("account.twoFactor.loginRecoveryHint") : t("account.twoFactor.loginHint") }}
        </p>
      </div>
      <form class="space-y-5" data-testid="two-factor-form" @submit.prevent="submit">
        <UiFormField :label="useRecovery ? t('account.twoFactor.recoveryCode') : t('account.twoFactor.code')" :error="error">
          <UiInput
            v-model="code"
            :inputmode="useRecovery ? 'text' : 'numeric'"
            :autocomplete="useRecovery ? 'off' : 'one-time-code'"
            :maxlength="useRecovery ? 16 : 8"
            :placeholder="useRecovery ? 'abcde-fghjk' : '123456'"
            autofocus
            class="text-center font-mono text-lg tracking-widest"
            data-testid="two-factor-code"
          />
        </UiFormField>
        <UiButton class="w-full" size="lg" type="submit" :loading="loading">{{ t("account.twoFactor.verify") }}</UiButton>
      </form>
      <div class="mt-5 flex flex-col items-center gap-1 text-sm">
        <button
          type="button"
          class="font-medium text-primary-700 hover:underline [@media(pointer:coarse)]:min-h-[44px]"
          data-testid="toggle-recovery"
          @click="useRecovery = !useRecovery; code = ''; error = ''"
        >
          {{ useRecovery ? t("account.twoFactor.useApp") : t("account.twoFactor.useRecovery") }}
        </button>
        <NuxtLink to="/auth/login" class="text-slate-600 hover:underline [@media(pointer:coarse)]:min-h-[44px] inline-flex items-center">
          {{ t("account.twoFactor.backToLogin") }}
        </NuxtLink>
      </div>
    </UiCard>
  </div>
</template>
