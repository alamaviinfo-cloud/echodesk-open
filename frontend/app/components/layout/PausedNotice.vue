<script setup lang="ts">
import { PauseCircle } from "lucide-vue-next";

/** An organization whose access is paused: shown instead of pages that would only answer 403. */
const { t } = useI18n();
const { several, ensure } = useMyCharities();
onMounted(() => void ensure());
</script>

<template>
  <div class="mx-auto max-w-lg py-16 text-center" data-testid="charity-suspended">
    <div class="mx-auto mb-5 grid size-14 place-items-center rounded-2xl bg-red-50 text-red-700 ring-1 ring-red-200">
      <PauseCircle class="size-7" aria-hidden="true" />
    </div>
    <h1 class="text-xl font-semibold text-foreground">{{ t("noAccess.pausedTitle") }}</h1>
    <p class="mt-2 text-sm text-slate-600">{{ t("noAccess.pausedBody") }}</p>
    <div v-if="several" class="mt-6 flex justify-center">
      <UiButton variant="outline" @click="navigateTo('/auth/select-charity')">{{ t("noAccess.pausedSwitch") }}</UiButton>
    </div>
  </div>
</template>
