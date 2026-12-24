<script setup lang="ts">
import { ref, watch } from "vue";
import { AlertCircle, Check } from "lucide-vue-next";
import type { SaveState } from "~/composables/useAutosave";
import { useCamUi } from "~/composables/useCamUi";

const props = defineProps<{ state: SaveState }>();
const emit = defineEmits<{ retry: [] }>();

const { t } = useI18n();
// "Saved" is confirmation, not status: show it briefly, then get out of the way.
const showSaved = ref(false);
let timer: ReturnType<typeof setTimeout> | null = null;

watch(
  () => props.state,
  (state) => {
    if (timer) clearTimeout(timer);
    showSaved.value = state === "saved";
    if (state === "saved") timer = setTimeout(() => (showSaved.value = false), 2500);
  },
  { immediate: true },
);
// The state colours of the glass roles.
const cam = useCamUi();
</script>

<template>
  <span :class="cam ? 'cam-save inline-flex items-center' : 'inline-flex min-h-6 items-center text-xs'" role="status" aria-live="polite" data-testid="save-status">
    <Transition name="fade" mode="out-in">
      <span v-if="state === 'saving'" key="saving" :class="cam ? 'cam-save-state cam-save-state--saving' : 'inline-flex items-center gap-1.5 text-muted-foreground'">
        <UiSpinner class="size-3" />{{ t("common.saving") }}
      </span>
      <span v-else-if="state === 'error'" key="error" :class="cam ? 'cam-save-state cam-save-state--error' : 'inline-flex items-center gap-1.5 font-medium text-danger'">
        <AlertCircle class="size-3.5" />{{ t("common.saveFailed") }}
        <button type="button" :class="cam ? 'cam-save-retry' : 'underline underline-offset-2 hover:text-red-700'" @click="emit('retry')">{{ t("common.retry") }}</button>
      </span>
      <span v-else-if="showSaved" key="saved" :class="cam ? 'cam-save-state cam-save-state--saved' : 'inline-flex items-center gap-1.5 text-success'">
        <Check class="size-3.5" />{{ t("common.saved") }}
      </span>
    </Transition>
  </span>
</template>
