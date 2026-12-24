<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { useOnlineStatus } from "~/composables/useOnlineStatus";

/**
 * The shell's connection pill: a floating dense-glass pill
 * while the browser is offline, then "Back online" for a moment. The staff app keeps nothing on the device,
 * so it says changes cannot be sent rather than counting waiting ones (the quick flows' own `CamOfflineNote` stays).
 * The phone forms (`…/collect`) do keep what is filled in and say so themselves: no opposite word from here.
 */
const RECONNECTED_MS = 3500;
const { t } = useI18n();
const online = useOnlineStatus();
const route = useRoute();
const keepsOffline = computed(() => /\/collect(\/|$)/.test(route.path));
const state = ref<"offline" | "back" | null>(null);
let timer: ReturnType<typeof setTimeout> | undefined;

watch(online, (now) => {
  clearTimeout(timer);
  if (!now) {
    state.value = "offline";
    return;
  }
  if (state.value !== "offline") return;
  state.value = "back";
  timer = setTimeout(() => (state.value = null), RECONNECTED_MS);
}, { immediate: true });
onBeforeUnmount(() => clearTimeout(timer));
</script>

<template>
  <div class="cam-connection" role="status" aria-live="polite">
    <UiGlass v-if="state && !(state === 'offline' && keepsOffline)" dense class="cam-connection-pill" :data-state="state" data-testid="cam-connection">
      <span class="cam-connection-dot" aria-hidden="true" />
      <span><b>{{ t(`ui.cam.connection.${state}.title`) }}</b> {{ t(`ui.cam.connection.${state}.body`) }}</span>
    </UiGlass>
  </div>
</template>
