<script setup lang="ts">
import { Smartphone } from "lucide-vue-next";

/** The "Shared device" switch: while on, forms filled in offline are never stored on a device. */
const { t } = useI18n();
const api = useApi();
const toast = useToast();
const device = useSharedDevice();

const shared = ref(false);
const loading = ref(true);
const failed = ref(false);
const saving = ref(false);

async function load() {
  loading.value = true;
  failed.value = false;
  try {
    shared.value = await device.read();
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}
onMounted(load);

async function toggle() {
  const next = !shared.value;
  shared.value = next;
  saving.value = true;
  try {
    await device.write(next);
  } catch (err) {
    shared.value = !next;
    toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiCard class="p-6" data-testid="account-shared-device">
    <UiSkeletonList v-if="loading" :rows="1" />
    <UiErrorState v-else-if="failed" compact @retry="load" />
    <div v-else class="flex items-start gap-3">
      <span class="grid size-9 shrink-0 place-items-center rounded-lg bg-primary-50 text-primary-600" aria-hidden="true"><Smartphone class="size-4" /></span>
      <span class="min-w-0 flex-1">
        <span id="shared-device-title" class="block font-semibold">{{ t("account.sharedDevice.title") }}</span>
        <span id="shared-device-hint" class="mt-0.5 block text-sm text-slate-600">{{ t("account.sharedDevice.hint") }}</span>
      </span>
      <UiSwitch :checked="shared" :disabled="saving" :busy="saving" labelledby="shared-device-title" describedby="shared-device-hint" testid="account-shared-device-switch" @change="toggle" />
    </div>
  </UiCard>
</template>
