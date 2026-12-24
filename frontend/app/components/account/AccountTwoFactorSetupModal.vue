<script setup lang="ts">
import QRCode from "qrcode";
import type { TwoFactorSetup } from "~/types/account";
import { normalizeTwoFactorCode } from "~/utils/twoFactorCode";

/**
 * Turning on two-factor sign-in: password → QR code (or the key typed in) → the first code from the app → the recovery codes, shown once.
 */
const props = defineProps<{
  open: boolean;
  start: (password: string) => Promise<TwoFactorSetup>;
  confirm: (code: string) => Promise<string[]>;
}>();
const emit = defineEmits<{ close: [] }>();

const { t } = useI18n();
const api = useApi();

type Step = "password" | "scan" | "codes";
const step = ref<Step>("password");
const password = ref("");
const code = ref("");
const setup = ref<TwoFactorSetup | null>(null);
const qr = ref("");
const recoveryCodes = ref<string[]>([]);
const busy = ref(false);
const error = ref("");

function reset() {
  step.value = "password";
  password.value = code.value = qr.value = error.value = "";
  setup.value = null;
  recoveryCodes.value = [];
}

watch(
  () => props.open,
  reset,
);

async function begin() {
  error.value = "";
  busy.value = true;
  try {
    setup.value = await props.start(password.value);
    qr.value = await QRCode.toDataURL(setup.value.otpauth_uri, { margin: 1, width: 240 });
    step.value = "scan";
  } catch (err) {
    error.value = api.resolveError(err);
  } finally {
    busy.value = false;
  }
}

async function finish() {
  error.value = "";
  busy.value = true;
  try {
    recoveryCodes.value = await props.confirm(normalizeTwoFactorCode(code.value));
    step.value = "codes";
  } catch (err) {
    error.value = api.resolveError(err);
  } finally {
    busy.value = false;
  }
}

const secretGroups = computed(() => (setup.value?.secret.match(/.{1,4}/g) ?? []).join(" "));
</script>

<template>
  <UiModal :open="open" :title="t('account.twoFactor.setupTitle')" size="md" :persistent="step === 'codes'" :guard="false" @close="emit('close')">
    <form v-if="step === 'password'" id="two-factor-password" class="space-y-4" @submit.prevent="begin()">
      <p class="text-sm text-slate-700">{{ t("account.twoFactor.passwordStep") }}</p>
      <UiFormField :label="t('account.currentPassword')" required :error="error">
        <UiInput v-model="password" type="password" autocomplete="current-password" data-testid="two-factor-password" />
      </UiFormField>
    </form>

    <form v-else-if="step === 'scan'" id="two-factor-scan" class="space-y-4" @submit.prevent="finish">
      <p class="text-sm text-slate-700">{{ t("account.twoFactor.scanStep") }}</p>
      <div class="flex flex-col items-center gap-3 sm:flex-row sm:items-start">
        <img v-if="qr" :src="qr" :alt="t('account.twoFactor.qrAlt')" class="size-44 rounded-lg border border-border bg-logo-surface p-1" data-testid="two-factor-qr" />
        <div class="min-w-0 text-sm">
          <p class="text-slate-600">{{ t("account.twoFactor.manualKey") }}</p>
          <p class="mt-1 break-all font-mono text-sm font-semibold tracking-wider text-foreground" data-testid="two-factor-secret">{{ secretGroups }}</p>
        </div>
      </div>
      <UiFormField :label="t('account.twoFactor.code')" required :error="error">
        <UiInput v-model="code" inputmode="numeric" autocomplete="one-time-code" maxlength="8" placeholder="123456" class="font-mono tracking-widest" data-testid="two-factor-confirm-code" />
      </UiFormField>
    </form>

    <AccountRecoveryCodes v-else :codes="recoveryCodes" />

    <template #footer>
      <UiButton v-if="step === 'password'" type="submit" form="two-factor-password" :loading="busy" :disabled="!password">{{ t("account.twoFactor.continue") }}</UiButton>
      <UiButton v-else-if="step === 'scan'" type="submit" form="two-factor-scan" :loading="busy" :disabled="!code.trim()">{{ t("account.twoFactor.enable") }}</UiButton>
      <UiButton v-else data-testid="two-factor-done" @click="emit('close')">{{ t("account.twoFactor.codesSaved") }}</UiButton>
    </template>
  </UiModal>
</template>
