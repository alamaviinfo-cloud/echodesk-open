<script setup lang="ts">
import { ArrowRight, Save } from "lucide-vue-next";
import CamOfflineNote from "~/components/CamOfflineNote.vue";

/**
 * The beneficiary flow's pinned action: "Next" until the consent step, then "Save". A lost connection is said above Save; nothing is queued, the answers stay on the page.
 */
defineProps<{ step: string; saving: boolean }>();
const emit = defineEmits<{ next: []; save: [] }>();
const { t } = useI18n();
</script>

<template>
  <UiButton v-if="step !== 'consent'" class="h-14 w-full text-base" data-testid="quick-next" @click="emit('next')">
    {{ t("quick.next") }} <ArrowRight class="size-5" aria-hidden="true" />
  </UiButton>
  <template v-else>
    <CamOfflineNote class="mb-v2-8" :text="t('quick.cam.offlineSave')" />
    <UiButton class="h-14 w-full text-base" :loading="saving" data-testid="quick-save-beneficiary" @click="emit('save')">
      <Save v-if="!saving" class="size-5" aria-hidden="true" /> {{ t("quick.beneficiary.save") }}
    </UiButton>
  </template>
</template>
