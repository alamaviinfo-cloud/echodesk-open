<script setup lang="ts">
import { ref } from "vue";
import { LocateFixed, X } from "lucide-vue-next";
import type { GpsPoint } from "~/utils/assessments/form";

/** "Use my location" (optional): the device's position once, on the tap only, as the surveys' GPS question does. */
defineProps<{ modelValue: GpsPoint | null }>();
const emit = defineEmits<{ "update:modelValue": [value: GpsPoint | null] }>();
const { t } = useI18n();
const fmt = useFormat();
const busy = ref(false);
const problem = ref<"" | "unsupported" | "denied" | "failed">("");

function locate() {
  if (typeof navigator === "undefined" || !navigator.geolocation) return void (problem.value = "unsupported");
  busy.value = true;
  problem.value = "";
  navigator.geolocation.getCurrentPosition(
    (position) => {
      busy.value = false;
      const { latitude, longitude, accuracy } = position.coords;
      emit("update:modelValue", { lat: latitude, lng: longitude, accuracy: Number.isFinite(accuracy) ? Math.round(accuracy) : null });
    },
    (error) => {
      busy.value = false;
      problem.value = error.code === 1 ? "denied" : "failed";
    },
    { enableHighAccuracy: true, timeout: 20_000, maximumAge: 30_000 },
  );
}
</script>

<template>
  <div class="space-y-v2-8">
    <div v-if="modelValue" class="flex items-center gap-v2-12 rounded-v2-md border border-v2-border bg-v2-surface px-v2-12 py-v2-8" data-testid="assessment-gps-value">
      <LocateFixed class="size-5 shrink-0 text-v2-done" aria-hidden="true" />
      <div class="min-w-0 flex-1 text-sm">
        <p class="font-medium tabular-nums" dir="ltr">{{ fmt.number(modelValue.lat, 5) }}, {{ fmt.number(modelValue.lng, 5) }}</p>
        <p v-if="modelValue.accuracy !== null" class="text-v2-muted">{{ t("assessments.collect.gpsAccuracy", { meters: modelValue.accuracy }) }}</p>
      </div>
      <UiIconButton :label="t('assessments.collect.gpsClear')" @click="emit('update:modelValue', null)"><X class="size-5" /></UiIconButton>
    </div>
    <UiButton v-else type="button" variant="outline" class="h-12 w-full text-base" :loading="busy" data-testid="assessment-gps-take" @click="locate">
      <LocateFixed class="size-5" aria-hidden="true" /> {{ t("assessments.collect.gpsTake") }}
    </UiButton>
    <p v-if="problem" class="text-sm text-v2-waiting" role="status">{{ t(`assessments.collect.gps.${problem}`) }}</p>
  </div>
</template>
