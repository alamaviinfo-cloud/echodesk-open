<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useTransparency } from "~/composables/useTransparency";
const { t } = useI18n();
const { reduce, setReduce } = useTransparency();
// The stored choice lives on the device: enable only after hydration, like the colour mode select.
const mounted = ref(false);
onMounted(() => { mounted.value = true; });
</script>

<template>
  <label class="mt-v2-16 flex items-start justify-between gap-v2-16" data-testid="reduce-transparency">
    <span>
      <span id="reduce-transparency-title" class="block text-v2-body font-v2-strong text-v2-strong">{{ t("appearance.reduceTransparency") }}</span>
      <span id="reduce-transparency-hint" class="block text-v2-body-sm text-v2-muted">{{ t("appearance.reduceTransparencyHint") }}</span>
    </span>
    <UiSwitch
      :checked="reduce"
      :disabled="!mounted"
      labelledby="reduce-transparency-title"
      describedby="reduce-transparency-hint"
      testid="reduce-transparency-switch"
      @change="setReduce(($event.target as HTMLInputElement).checked)"
    />
  </label>
</template>
