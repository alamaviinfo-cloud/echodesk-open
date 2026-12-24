<script setup lang="ts">
import { ShieldCheck, ShieldOff } from "lucide-vue-next";
import { normalizeTwoFactorCode } from "~/utils/twoFactorCode";
import { useTwoFactor } from "~/composables/useTwoFactor";

/** Account → two-factor sign-in: turn it on (authenticator app), new recovery codes, turn it off. */
const { t } = useI18n();
const fmt = useFormat();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const twoFactor = useTwoFactor();
const { refresh: refreshUser } = useCurrentUser();

const setupOpen = ref(false);
const freshCodes = ref<string[]>([]);
const status = computed(() => twoFactor.status.value);

async function askCode(message: string, danger = false): Promise<string | null> {
  const value = await dialog.prompt({
    title: t("account.twoFactor.title"),
    message,
    inputLabel: t("account.twoFactor.codeOrRecovery"),
    placeholder: "123456",
    required: true,
    danger,
  });
  return value ? normalizeTwoFactorCode(value) : null;
}

async function closeSetup() {
  setupOpen.value = false;
  await twoFactor.load();
  void refreshUser();
}

async function regenerate() {
  const code = await askCode(t("account.twoFactor.regenerateConfirm"));
  if (!code) return;
  try {
    freshCodes.value = await twoFactor.regenerateRecoveryCodes(code);
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

async function disable() {
  const code = await askCode(t("account.twoFactor.disableConfirm"), true);
  if (!code) return;
  try {
    await twoFactor.disable(code);
    void refreshUser();
    toast.success(t("account.twoFactor.disabled"));
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

onMounted(twoFactor.load);
</script>

<template>
  <UiCard class="p-6" data-testid="two-factor-card">
    <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-3">
        <div class="grid size-9 place-items-center rounded-lg bg-emerald-50 text-emerald-700" aria-hidden="true">
          <ShieldCheck class="size-4" :stroke-width="2.5" />
        </div>
        <div>
          <h2 class="font-semibold">{{ t("account.twoFactor.title") }}</h2>
          <p class="text-xs text-muted-foreground">{{ t("account.twoFactor.subtitle") }}</p>
        </div>
      </div>
      <UiBadge v-if="status" :variant="status.enabled ? 'success' : 'default'" data-testid="two-factor-state">
        {{ status.enabled ? t("account.twoFactor.on") : t("account.twoFactor.off") }}
      </UiBadge>
    </div>

    <UiSkeletonList v-if="twoFactor.loading.value && !status" :rows="1" />
    <UiErrorState v-else-if="twoFactor.loadFailed.value" compact @retry="twoFactor.load" />

    <template v-else-if="status && !status.enabled">
      <p class="text-sm text-slate-600">{{ t("account.twoFactor.offHint") }}</p>
      <p v-if="status.recommended" class="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800" data-testid="two-factor-recommended">
        {{ t("account.twoFactor.recommended") }}
      </p>
      <UiButton class="mt-4" data-testid="two-factor-enable" @click="setupOpen = true">
        <ShieldCheck class="size-4" /> {{ t("account.twoFactor.enable") }}
      </UiButton>
    </template>

    <template v-else-if="status">
      <p class="text-sm text-slate-700">
        {{ status.confirmed_at ? t("account.twoFactor.onSince", { date: fmt.date(status.confirmed_at) }) : t("account.twoFactor.on") }}
      </p>
      <p class="mt-1 text-sm" :class="status.recovery_codes_left <= 2 ? 'text-amber-700' : 'text-slate-600'" data-testid="two-factor-codes-left">
        {{ t("account.twoFactor.codesLeft", { n: status.recovery_codes_left }) }}
      </p>
      <div class="mt-4 flex flex-wrap gap-2">
        <UiButton variant="outline" size="sm" @click="regenerate">{{ t("account.twoFactor.regenerate") }}</UiButton>
        <UiButton variant="ghost" size="sm" class="text-red-700" data-testid="two-factor-disable" @click="disable">
          <ShieldOff class="size-4" /> {{ t("account.twoFactor.disable") }}
        </UiButton>
      </div>
    </template>

    <AccountTwoFactorSetupModal
      :open="setupOpen"
      :start="twoFactor.start"
      :confirm="twoFactor.confirm"
      @close="closeSetup"
    />
    <UiModal :open="freshCodes.length > 0" :title="t('account.twoFactor.recoveryCodes')" size="md" persistent :guard="false" @close="freshCodes = []">
      <AccountRecoveryCodes :codes="freshCodes" />
      <template #footer>
        <UiButton @click="freshCodes = []">{{ t("account.twoFactor.codesSaved") }}</UiButton>
      </template>
    </UiModal>
  </UiCard>
</template>
