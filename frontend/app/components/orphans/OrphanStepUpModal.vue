<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ShieldCheck } from "lucide-vue-next";
import type { StepUpMethod } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";

// The step-up of this sign-in before a child's identity or document opens: password, the 2FA code, or (accounts
// with neither) a fresh sign-in. What is typed stays in this dialog and is cleared when it closes.
// `introKey`: the sentence saying what the step-up opens; default the child's identity and documents.
const props = withDefaults(
  defineProps<{ open: boolean; introKey?: string }>(),
  { introKey: "orphans.stepUp.intro" },
);
const emit = defineEmits<{ verified: []; close: [] }>();

const { t } = useI18n();
const orphans = useOrphans();
const api = useApi();
const method = ref<StepUpMethod | null>(null);
const secret = ref("");
const error = ref("");
const busy = ref(false);
const loadFailed = ref(false);

async function loadMethod() {
  method.value = null;
  loadFailed.value = false;
  try {
    const status = await orphans.stepUpStatus();
    if (status.unlocked_until && Date.parse(status.unlocked_until) > Date.now()) return emit("verified");
    method.value = status.method;
  } catch (err) {
    error.value = api.resolveError(err);
    loadFailed.value = true;
  }
}

watch(() => props.open, (open) => {
  secret.value = "";
  error.value = "";
  if (open) void loadMethod();
}, { immediate: true });

const canSubmit = computed(() =>
  !!method.value && method.value !== "unavailable" && (method.value === "sign_in" || secret.value.trim().length > 0));

async function submit() {
  if (!canSubmit.value || busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    await orphans.stepUp(method.value === "two_factor" ? { code: secret.value.trim() } : method.value === "password" ? { password: secret.value } : {});
    secret.value = "";
    emit("verified");
  } catch (err) {
    error.value = api.resolveError(err);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" size="sm" :title="t('orphans.stepUp.title')" :guard="false" @close="emit('close')">
    <form class="space-y-v2-12" data-testid="orphan-step-up" @submit.prevent="submit">
      <p class="flex items-start gap-v2-8 text-v2-body-sm text-v2-muted">
        <ShieldCheck class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        <span data-testid="step-up-intro">{{ t(introKey) }}</span>
      </p>
      <UiSkeleton v-if="!method && !loadFailed" class="h-10 w-full" />
      <UiFormField v-else-if="method === 'password'" :label="t('orphans.stepUp.password')" :error="error">
        <UiInput v-model="secret" type="password" autocomplete="current-password" data-testid="step-up-password" />
      </UiFormField>
      <UiFormField v-else-if="method === 'two_factor'" :label="t('orphans.stepUp.code')" :hint="t('orphans.stepUp.codeHint')" :error="error">
        <UiInput v-model="secret" inputmode="numeric" autocomplete="one-time-code" data-testid="step-up-code" />
      </UiFormField>
      <p v-else-if="method === 'sign_in'" class="text-v2-body-sm" data-testid="step-up-sign-in">{{ t("orphans.stepUp.signIn") }}</p>
      <p v-else-if="method === 'unavailable'" class="text-v2-body-sm text-v2-problem" role="alert">{{ t("errors.error.orphans.step_up_unavailable") }}</p>
      <p v-if="error && (method === 'sign_in' || loadFailed)" class="text-v2-body-sm text-v2-problem" role="alert">{{ error }}</p>
      <p class="text-v2-caption text-v2-muted">{{ t("orphans.stepUp.logged") }}</p>
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton :disabled="!canSubmit" :loading="busy" data-testid="step-up-submit" @click="submit">{{ t("orphans.stepUp.submit") }}</UiButton>
    </template>
  </UiModal>
</template>
