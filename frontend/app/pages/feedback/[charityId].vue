<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from "vue";
import { AlertCircle, CheckCircle2, MessageSquareHeart, SearchX } from "lucide-vue-next";
import PublicBrandHeader from "~/components/public/PublicBrandHeader.vue";
import PublicShell from "~/components/outside/PublicShell.vue";
import PublicSatisfactionPicker from "~/components/public/PublicSatisfactionPicker.vue";
import PublicStateCard from "~/components/public/PublicStateCard.vue";
import { useCamPublicField } from "~/composables/useCamPublicField";

// Public page — no auth middleware on purpose; beneficiaries open this link/QR.
definePageMeta({ layout: false });

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const TYPES = ["complaint", "suggestion", "appreciation", "question", "request"] as const;

const { t } = useI18n();
const route = useRoute();
const config = useRuntimeConfig();

const charityId = computed(() => String(route.params.charityId ?? ""));

/** What the form shows of the organization before anything is sent. */
interface PublicFeedbackForm {
  charity_name: string;
  charity_logo_url: string;
  charity_privacy_url: string;
  charity_color: string;
}

const info = ref<PublicFeedbackForm | null>(null);
const state = ref<"loading" | "ready" | "notFound" | "error">("loading");
const form = reactive({ type: "suggestion", message: "", contact_name: "", contact_phone: "", satisfaction: null as number | null });
const messageError = ref("");
const submitError = ref("");
const submitting = ref(false);
const done = ref(false);
const doneHeading = ref<HTMLElement | null>(null);
const formEl = ref<HTMLFormElement | null>(null);

// The light field in the organization's colour, the form a sheet, the thanks a full
// drop; classes only, so a half-typed message survives the switch after hydration.
const field = ref<HTMLElement | null>(null);
const cam = useCamPublicField(field, () => (info.value?.charity_color ?? ""));
const rootClass = computed(() => (cam.value ? "cam-field cam-public" : ["min-h-screen px-4 py-6 sm:py-10", "bg-v2-canvas"]));

useHead({ title: computed(() => (info.value ? `${t("beneficiaries.publicFeedbackTitle")} · ${info.value.charity_name}` : t("beneficiaries.publicFeedbackTitle"))) });

async function load() {
  state.value = "loading";
  if (!UUID_RE.test(charityId.value)) {
    state.value = "notFound";
    return;
  }
  try {
    const res = await fetch(`${config.public.apiBase}/public/charities/${charityId.value}/feedback-form`);
    if (res.status === 404 || res.status === 422) {
      state.value = "notFound";
      return;
    }
    if (!res.ok) throw new Error(String(res.status));
    info.value = (await res.json()) as PublicFeedbackForm;
    state.value = "ready";
  } catch {
    state.value = "error";
  }
}

onMounted(load);

async function submit() {
  submitError.value = "";
  messageError.value = form.message.trim() ? "" : t("beneficiaries.publicMsgRequired");
  if (messageError.value) {
    await nextTick();
    formEl.value?.querySelector<HTMLElement>("[data-field=message] textarea")?.focus();
    return;
  }
  submitting.value = true;
  try {
    const res = await fetch(`${config.public.apiBase}/public/beneficiary-feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        charity_id: charityId.value,
        type: form.type,
        message: form.message.trim(),
        contact_name: form.contact_name.trim(),
        contact_phone: form.contact_phone.trim(),
        satisfaction: form.satisfaction,
      }),
    });
    if (!res.ok) {
      submitError.value = t("errors.generic");
      return;
    }
    done.value = true;
    await nextTick();
    window.scrollTo?.({ top: 0 });
    doneHeading.value?.focus();
  } catch {
    submitError.value = t("errors.network");
  } finally {
    submitting.value = false;
  }
}

function startAgain() {
  Object.assign(form, { type: "suggestion", message: "", contact_name: "", contact_phone: "", satisfaction: null });
  done.value = false;
}
</script>

<template>
  <div ref="field" :class="rootClass">
    <PublicShell :color="info?.charity_color" locale-switch>
    <!-- kanit C-20: with the shell, as wide as the other public forms (registration, application). -->
    <main class="mx-auto max-w-xl">
      <div v-if="state === 'loading'" class="space-y-4" aria-busy="true">
        <span class="sr-only" role="status">{{ t("common.loading") }}</span>
        <UiSkeleton class="h-12 w-56" />
        <UiSkeleton class="h-96 w-full rounded-2xl" />
      </div>

      <PublicStateCard
        v-else-if="state === 'notFound'"
        :icon="SearchX"
        :title="t('beneficiaries.publicFormNotFound')"
        :hint="t('beneficiaries.publicFormNotFoundHint')"
      />

      <UiErrorState v-else-if="state === 'error'" :message="t('publicPage.loadFailed')" @retry="load" />

      <template v-else-if="info">
        <PublicBrandHeader :name="info.charity_name" :logo-url="info.charity_logo_url" />

        <UiCard v-if="done" :class="cam ? 'cam-public-state p-v2-24' : 'px-6 py-10 text-center'" data-testid="feedback-done">
          <UiStatusRing v-if="cam" family="done" class="cam-public-ring cam-state--done" />
          <CheckCircle2 v-else class="mx-auto mb-3 size-14 text-emerald-600" aria-hidden="true" />
          <h1 ref="doneHeading" tabindex="-1" :class="cam ? 'cam-public-title outline-none' : 'text-xl font-bold outline-none'">{{ t("beneficiaries.publicThanksTitle") }}</h1>
          <p :class="cam ? 'cam-public-lede' : 'mt-1 text-base text-slate-700 sm:text-sm'">{{ t("beneficiaries.publicThanks") }}</p>
          <p :class="cam ? 'cam-public-lede' : 'mx-auto mt-2 max-w-sm text-base text-slate-600 sm:text-sm'">{{ t("beneficiaries.publicThanksHint", { charity: info.charity_name }) }}</p>
          <UiButton variant="outline" size="lg" class="mt-6" data-testid="feedback-again" @click="startAgain">
            {{ t("beneficiaries.publicSendAnother") }}
          </UiButton>
        </UiCard>

        <UiCard v-else class="p-5 sm:p-6">
          <div class="mb-5 flex items-start gap-3">
            <div v-if="!cam" class="grid size-11 shrink-0 place-items-center rounded-2xl bg-primary-100" aria-hidden="true">
              <MessageSquareHeart class="size-6 text-primary-600" />
            </div>
            <div class="min-w-0">
              <h1 :class="cam ? 'cam-public-title' : 'text-xl font-bold leading-tight'">{{ t("beneficiaries.publicFeedbackTitle") }}</h1>
              <p :class="cam ? 'cam-public-lede mt-v2-4' : 'mt-0.5 text-base text-slate-600 sm:text-sm'">{{ t("beneficiaries.publicFeedbackHint") }}</p>
            </div>
          </div>

          <form ref="formEl" class="space-y-5" novalidate data-testid="feedback-form" @submit.prevent="submit">
            <UiFormField :label="t('beneficiaries.fbType')">
              <select v-model="form.type" class="ui-select h-11 text-base sm:text-sm" data-testid="feedback-type">
                <option v-for="ty in TYPES" :key="ty" :value="ty">{{ t(`beneficiaries.fb_${ty}`) }}</option>
              </select>
            </UiFormField>
            <UiFormField :label="t('beneficiaries.message')" required :error="messageError" data-field="message">
              <UiTextarea
                v-model="form.message"
                :rows="5"
                maxlength="5000"
                :placeholder="t('beneficiaries.publicMsgPlaceholder')"
                @update:model-value="messageError = ''"
              />
            </UiFormField>
            <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <UiFormField :label="`${t('beneficiaries.contactName')} (${t('common.optional')})`">
                <UiInput v-model="form.contact_name" class="h-11" autocomplete="name" autocapitalize="words" maxlength="255" />
              </UiFormField>
              <UiFormField :label="`${t('beneficiaries.phone')} (${t('common.optional')})`">
                <UiInput v-model="form.contact_phone" class="h-11" type="tel" inputmode="tel" autocomplete="tel" maxlength="50" />
              </UiFormField>
            </div>
            <PublicSatisfactionPicker v-model="form.satisfaction" :label="t('beneficiaries.satisfaction')" />

            <p class="text-sm leading-relaxed text-slate-600 sm:text-xs" data-testid="kvkk-notice">
              {{ t("beneficiaries.publicPrivacyNotice") }}
              <a
                v-if="info?.charity_privacy_url"
                :href="info.charity_privacy_url"
                target="_blank"
                rel="noopener"
                class="font-medium text-primary-700 underline underline-offset-2"
                data-testid="kvkk-policy-link"
              >{{ t("publicPage.privacyPolicyLink") }}</a>
            </p>
            <div aria-live="polite" aria-atomic="true" data-testid="submit-error">
              <p v-if="submitError" class="flex items-start gap-2 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-800">
                <AlertCircle class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ submitError }}
              </p>
            </div>
            <UiButton type="submit" size="lg" class="w-full" :loading="submitting" data-testid="feedback-submit">
              {{ submitting ? t("publicPage.sending") : t("beneficiaries.publicSubmit") }}
            </UiButton>
          </form>
        </UiCard>
      </template>
    </main>
    </PublicShell>
  </div>
</template>
