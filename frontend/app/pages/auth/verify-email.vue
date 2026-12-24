<script setup lang="ts">
import { CircleAlert, CircleCheck } from "lucide-vue-next";

// Opened from the verification e-mail: /auth/verify-email?token=…
// No login needed (the link may be opened on another device); signed-in
// people can ask for a fresh link when this one no longer works.
definePageMeta({ layout: "auth" });

const ALREADY_VERIFIED = "error.auth.email_already_verified";

const { t, locale } = useI18n();
const api = useApi();
const auth = useAuth();
const route = useRoute();
const toast = useToast();
const currentUser = useCurrentUser();
usePageTitle(computed(() => t("auth.verify.title")));

const token = typeof route.query.token === "string" ? route.query.token : "";
const state = ref<"checking" | "done" | "invalid" | "failed">("checking");
const resending = ref(false);
const signedIn = computed(() => auth.isAuthenticated.value);

async function confirm() {
  if (!token) {
    state.value = "invalid";
    return;
  }
  state.value = "checking";
  try {
    await api.post("/auth/verify-email/confirm", { token });
    state.value = "done";
    if (signedIn.value) await currentUser.refresh();
  } catch (err) {
    state.value = (err as { status?: number }).status === 400 ? "invalid" : "failed";
  }
}

async function resend() {
  resending.value = true;
  try {
    await api.post("/auth/verify-email/request", { locale: locale.value });
    toast.success(t("auth.verify.sent"));
  } catch (err) {
    if ((err as { detail?: unknown }).detail === ALREADY_VERIFIED) state.value = "done";
    else toast.error(api.resolveError(err));
  } finally {
    resending.value = false;
  }
}

onMounted(confirm);
</script>

<template>
  <div class="w-full max-w-sm">
    <UiCard class="p-6 sm:p-8" data-testid="verify-page">
      <div v-if="state === 'checking'" class="space-y-3 text-center" aria-busy="true">
        <UiSpinner class="mx-auto" />
        <p class="text-sm text-slate-600">{{ t("auth.verify.checking") }}</p>
      </div>

      <UiErrorState v-else-if="state === 'failed'" compact @retry="confirm" />

      <div v-else-if="state === 'done'" class="text-center" role="status" data-testid="verify-done">
        <CircleCheck class="mx-auto mb-3 size-10 text-emerald-600" aria-hidden="true" />
        <h1 class="text-xl font-semibold tracking-tight">{{ t("auth.verify.doneTitle") }}</h1>
        <p class="mt-2 text-sm text-slate-700">{{ t("auth.verify.doneBody") }}</p>
        <UiButton class="mt-6 w-full" size="lg" @click="navigateTo(signedIn ? '/today' : '/auth/login')">
          {{ signedIn ? t("auth.verify.goToApp") : t("auth.verify.goToLogin") }}
        </UiButton>
      </div>

      <div v-else class="text-center" data-testid="verify-invalid">
        <CircleAlert class="mx-auto mb-3 size-10 text-amber-600" aria-hidden="true" />
        <h1 class="text-xl font-semibold tracking-tight">{{ t("auth.verify.invalidTitle") }}</h1>
        <p class="mt-2 text-sm text-slate-700">{{ t("auth.verify.invalidBody") }}</p>
        <UiButton v-if="signedIn" class="mt-6 w-full" :loading="resending" data-testid="verify-resend" @click="resend">
          {{ t("auth.verify.sendNew") }}
        </UiButton>
        <template v-else>
          <p class="mt-4 text-sm text-slate-600">{{ t("auth.verify.signInToResend") }}</p>
          <UiButton class="mt-4 w-full" @click="navigateTo('/auth/login')">{{ t("auth.verify.goToLogin") }}</UiButton>
        </template>
      </div>
    </UiCard>
  </div>
</template>
