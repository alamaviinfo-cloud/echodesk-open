<script setup lang="ts">
import { Palette } from "lucide-vue-next";
const { t } = useI18n();
</script>

<template>
  <UiCard class="p-6" data-testid="account-appearance">
    <div class="mb-4 flex items-center gap-3">
      <Palette class="size-5 text-primary" aria-hidden="true" />
      <h2 class="text-lg font-semibold text-foreground">{{ t("appearance.title") }}</h2>
    </div>
    <AppearanceSelect />
    <ReduceTransparencySwitch />
  </UiCard>
</template>
