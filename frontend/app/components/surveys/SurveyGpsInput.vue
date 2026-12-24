<script setup lang="ts">
import { computed, ref } from "vue";
import { LocateFixed, X } from "lucide-vue-next";
import type { GpsValue } from "~/types/surveys";
import { useSurveyChrome } from "~/composables/useSurveyChrome";
import { isGpsValue } from "~/utils/surveys/answers";

/** "Use my location": the device's position once (on the tap only), shown with its accuracy; can be cleared. */
const props = defineProps<{ modelValue: unknown }>();
const emit = defineEmits<{ "update:modelValue": [value: GpsValue | null] }>();
const st = useSurveyChrome();
const fmt = useFormat();
const busy = ref(false);
const problem = ref("");
const value = computed(() => (isGpsValue(props.modelValue) ? props.modelValue : null));
const supported = typeof navigator !== "undefined" && !!navigator.geolocation;

function locate() {
  if (!supported) return void (problem.value = "unsupported");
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
  <div class="space-y-2">
    <div v-if="value" class="flex items-center gap-3 rounded-xl border border-border bg-card px-3.5 py-2.5" data-testid="survey-gps-value">
      <LocateFixed class="size-5 shrink-0 text-success" aria-hidden="true" />
      <div class="min-w-0 flex-1 text-sm">
        <p class="font-medium tabular-nums" dir="ltr">{{ fmt.number(value.lat, 5) }}, {{ fmt.number(value.lng, 5) }}</p>
        <p v-if="value.accuracy !== null" class="text-muted-foreground">{{ st("surveys.renderer.gpsAccuracy", { meters: value.accuracy }) }}</p>
      </div>
      <UiIconButton :label="st('surveys.renderer.gpsClear')" data-testid="survey-gps-clear" @click="emit('update:modelValue', null)">
        <X class="size-5" />
      </UiIconButton>
    </div>
    <UiButton v-else type="button" variant="outline" class="h-12 w-full text-base" :loading="busy" data-testid="survey-gps-take" @click="locate">
      <LocateFixed class="size-5" aria-hidden="true" /> {{ st("surveys.renderer.gpsTake") }}
    </UiButton>
    <p v-if="problem" class="text-sm text-warning" role="status">{{ st(`surveys.renderer.gps.${problem}`) }}</p>
  </div>
</template>
