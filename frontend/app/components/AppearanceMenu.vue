<script setup lang="ts">
import { Monitor, Moon, Sun } from "lucide-vue-next";
import { useColorMode } from "~/composables/useColorMode";
const { t } = useI18n();
const { preference, ready, setPreference } = useColorMode();
const options = [{ value: "light", icon: Sun }, { value: "dark", icon: Moon }, { value: "system", icon: Monitor }] as const;
</script>

<template>
  <div class="my-1 border-t border-border" />
  <div role="group" :aria-label="t('appearance.title')">
    <p class="px-3 pb-1 pt-1.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{{ t("appearance.title") }}</p>
    <UiDropdownItem v-for="option in options" :key="option.value" :icon="option.icon" :checked="preference === option.value" :active="preference === option.value" :disabled="!ready" @select="setPreference(option.value)">
      {{ t(`appearance.${option.value}`) }}
    </UiDropdownItem>
  </div>
</template>
