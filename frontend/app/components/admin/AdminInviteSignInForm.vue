<script setup lang="ts">
import { Lock, Mail } from "lucide-vue-next";

// Sign-in right on the invitation page, so the person lands back here (and
// accepts) instead of being sent through organisation selection first. The
// page does the signing in: once it succeeds this form is replaced.
defineProps<{ loading: boolean; error: string }>();
const emit = defineEmits<{ submit: [email: string, password: string] }>();

const { t } = useI18n();
const email = ref("");
const password = ref("");
</script>

<template>
  <form class="space-y-4" data-testid="invite-sign-in" @submit.prevent="emit('submit', email.trim(), password)">
    <UiFormField :label="t('auth.email')">
      <div class="relative">
        <Mail class="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" aria-hidden="true" />
        <UiInput v-model="email" type="email" autocomplete="username" inputmode="email" required class="pl-10" />
      </div>
    </UiFormField>
    <UiFormField :label="t('auth.password')" :error="error">
      <div class="relative">
        <Lock class="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" aria-hidden="true" />
        <UiInput v-model="password" type="password" autocomplete="current-password" required class="pl-10" />
      </div>
    </UiFormField>
    <UiButton type="submit" class="w-full" :loading="loading">{{ t("invite.signInAndAccept") }}</UiButton>
  </form>
</template>
