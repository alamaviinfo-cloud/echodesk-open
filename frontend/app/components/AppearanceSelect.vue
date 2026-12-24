<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useColorMode } from "~/composables/useColorMode";
import { colorPreference } from "~/utils/colorMode";
const { t } = useI18n();
const { preference, ready, setPreference } = useColorMode();
const options = computed(() => ["light", "dark", "system"].map((value) => ({ value, label: t(`appearance.${value}`) })));
// The server cannot know the stored choice or the signed-in identity: enable only after hydration.
const mounted = ref(false);
onMounted(() => { mounted.value = true; });
</script>

<template>
  <UiFormField :label="t('appearance.choose')" :hint="t('appearance.hint')">
    <UiSelect :model-value="preference" :disabled="!mounted || !ready" :options="options" @update:model-value="setPreference(colorPreference($event))" />
  </UiFormField>
</template>
