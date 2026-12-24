<script setup lang="ts">
import { ArrowLeft, Mail } from "lucide-vue-next";

// The answer is the same whether or not the address has an account, so the
// confirmation never says "we sent it" — only "if it exists, we sent it".
definePageMeta({ layout: "auth", middleware: "guest" });

const { t, locale } = useI18n();
const api = useApi();
usePageTitle(computed(() => t("auth.forgot.title")));
// The "sent" state reads as a waiting ring (the inbox is next).

const email = ref("");
const sending = ref(false);
const sentTo = ref("");
const error = ref("");

async function submit() {
  error.value = "";
  const address = email.value.trim();
  if (!/^\S+@\S+\.\S+$/.test(address)) {
    error.value = t("auth.forgot.emailInvalid");
    return;
  }
  sending.value = true;
  try {
    await api.post("/auth/password-reset/request", { email: address, locale: locale.value });
    sentTo.value = address;
  } catch (err) {
    error.value = api.resolveError(err);
  } finally {
    sending.value = false;
  }
}

function tryAnother() {
  sentTo.value = "";
  email.value = "";
}
</script>

<template>
  <div class="w-full max-w-sm">
    <UiCard class="p-6 sm:p-8">
      <div v-if="sentTo" class="cam-auth-state" role="status" data-testid="forgot-sent">
        <UiStatusRing family="waiting" class="cam-auth-ring cam-state--waiting" />
        <h1 class="cam-auth-title">{{ t("auth.forgot.sentTitle") }}</h1>
        <p class="cam-auth-lede">{{ t("auth.forgot.sentBody", { email: sentTo }) }}</p>
        <p class="mt-2 text-xs text-slate-600">{{ t("auth.forgot.spamHint") }}</p>
        <div class="mt-6 space-y-2">
          <UiButton class="w-full" @click="navigateTo('/auth/login')">{{ t("auth.forgot.backToLogin") }}</UiButton>
          <UiButton variant="ghost" size="sm" class="w-full" data-testid="forgot-try-another" @click="tryAnother">
            {{ t("auth.forgot.tryAnother") }}
          </UiButton>
        </div>
      </div>

      <template v-else>
        <div class="cam-auth-head">
          <h1 class="cam-auth-title">{{ t("auth.forgot.title") }}</h1>
          <p class="cam-auth-lede">{{ t("auth.forgot.subtitle") }}</p>
        </div>

        <form class="space-y-5" novalidate data-testid="forgot-form" @submit.prevent="submit">
          <UiFormField :label="t('auth.email')" :error="error">
            <div class="relative">
              <Mail class="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" aria-hidden="true" />
              <UiInput v-model="email" type="email" autocomplete="username" inputmode="email" required autofocus class="pl-10" />
            </div>
          </UiFormField>
          <UiButton class="w-full" size="lg" type="submit" :loading="sending">{{ t("auth.forgot.submit") }}</UiButton>
        </form>

        <div class="mt-4 text-center">
          <NuxtLink
            to="/auth/login"
            class="inline-flex items-center gap-1.5 text-sm font-medium text-slate-700 hover:text-primary-700 [@media(pointer:coarse)]:min-h-[44px]"
          >
            <ArrowLeft class="size-4" aria-hidden="true" /> {{ t("auth.forgot.backToLogin") }}
          </NuxtLink>
        </div>
      </template>
    </UiCard>
  </div>
</template>
