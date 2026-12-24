<script setup lang="ts">
import { reactive, ref } from "vue";
import { AlertCircle } from "lucide-vue-next";
import ApplyShell from "~/components/apply/ApplyShell.vue";
import ApplyStatusResult from "~/components/apply/ApplyStatusResult.vue";
import { useCamUi } from "~/composables/useCamUi";
import type { PublicApplicationStatus } from "~/types/applications";

// "Follow your application": reference code + the phone (or e-mail) given on the form → status in plain words.
definePageMeta({ layout: false });

const { t } = useI18n();
const route = useRoute();
const config = useRuntimeConfig();
useHead({ title: computed(() => t("apply.status.title")) });

const embed = computed(() => route.query.embed === "1");
const by = ref<"phone" | "email">("phone");
const form = reactive({ code: typeof route.query.code === "string" ? route.query.code : "", contact: "" });
const errors = reactive<{ code?: string; contact?: string }>({});
const checking = ref(false);
const problem = ref("");
const result = ref<PublicApplicationStatus | null>(null);
// Classes only; the answer in the ring vocabulary (ApplyStatusResult).
const cam = useCamUi();

function validate(): boolean {
  errors.code = form.code.replace(/[^a-z0-9]/gi, "").length === 8 ? undefined : "apply.status.codeInvalid";
  errors.contact = form.contact.trim() ? undefined : by.value === "phone" ? "apply.status.phoneRequired" : "apply.status.emailRequired";
  return !errors.code && !errors.contact;
}

async function check() {
  problem.value = "";
  if (!validate() || checking.value) return;
  checking.value = true;
  try {
    const res = await fetch(`${config.public.apiBase}/public/applications/status`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code: form.code.trim(), [by.value]: form.contact.trim() }),
    });
    if (res.ok) {
      result.value = (await res.json()) as PublicApplicationStatus;
      return;
    }
    problem.value = res.status === 404 ? "apply.status.notFound" : res.status === 429 ? "apply.errors.tooMany" : "apply.errors.fixAndRetry";
  } catch {
    problem.value = "apply.errors.network";
  } finally {
    checking.value = false;
  }
}

function switchContact() {
  by.value = by.value === "phone" ? "email" : "phone";
  form.contact = "";
  errors.contact = undefined;
}
</script>

<template>
  <ApplyShell :embed="embed">
    <ApplyStatusResult v-if="result" :result="result" @again="result = null" />
    <UiCard v-else class="space-y-5 p-5 sm:p-6">
      <header class="space-y-1">
        <h1 :class="cam ? 'cam-public-title' : 'text-2xl font-semibold text-foreground'">{{ t("apply.status.title") }}</h1>
        <p :class="cam ? 'cam-public-lede' : 'text-base text-slate-600'">{{ t("apply.status.intro") }}</p>
      </header>
      <form class="space-y-4" novalidate data-testid="status-form" @submit.prevent="check">
        <UiFormField :label="t('apply.status.code')" :hint="t('apply.status.codeHint')" :error="errors.code ? t(errors.code) : undefined" required>
          <UiInput
            v-model="form.code"
            class="h-12 font-mono text-lg uppercase tracking-widest sm:text-lg"
            autocomplete="off"
            autocapitalize="characters"
            spellcheck="false"
            maxlength="12"
            data-testid="status-code"
          />
        </UiFormField>
        <UiFormField
          :label="by === 'phone' ? t('apply.status.phone') : t('apply.status.email')"
          :error="errors.contact ? t(errors.contact) : undefined"
          required
        >
          <UiInput
            v-model="form.contact"
            :type="by === 'phone' ? 'tel' : 'email'"
            :inputmode="by === 'phone' ? 'tel' : 'email'"
            :autocomplete="by === 'phone' ? 'tel' : 'email'"
            class="h-12 text-base sm:text-base"
            data-testid="status-contact"
          />
        </UiFormField>
        <button type="button" class="min-h-11 text-sm font-medium text-primary-700 underline-offset-2 hover:underline" @click="switchContact">
          {{ by === "phone" ? t("apply.status.useEmail") : t("apply.status.usePhone") }}
        </button>
        <p v-if="problem" class="flex items-start gap-2 rounded-lg bg-rose-50 px-3 py-2 text-base text-rose-800" role="alert" data-testid="status-problem">
          <AlertCircle class="mt-1 size-4 shrink-0" aria-hidden="true" /> {{ t(problem) }}
        </p>
        <UiButton type="submit" size="lg" class="h-12 w-full" :loading="checking" data-testid="status-submit">{{ t("apply.status.check") }}</UiButton>
      </form>
    </UiCard>
  </ApplyShell>
</template>
