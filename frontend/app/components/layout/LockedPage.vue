<script setup lang="ts">
import { onMounted, provide, ref } from "vue";
import { camDraw } from "~/utils/camMoments";
import { PRIMARY_GROUP_KEY, createPrimaryGroup } from "~/utils/camPrimary";

/** The "why is this page closed" sheet: the reason, what is needed and whom to ask; the page passes its own buttons. */
defineProps<{
  title: string;
  body: string;
  needed?: string;
  who?: string;
  /** The person's own role(s), in the UI language: says why the page is closed to them. */
  role?: string;
}>();

const { t } = useI18n();

// One primary action on the sheet; the others draw calm.
const root = ref<HTMLElement | null>(null);
provide(PRIMARY_GROUP_KEY, createPrimaryGroup(root));
onMounted(() => camDraw(root.value?.querySelector(".cam-locked-icon svg"), 600));
</script>

<template>
  <div ref="root" class="cam-locked" data-testid="no-access">
    <div class="cam-locked-icon">
      <CamStatusRings kind="forbidden" />
    </div>
    <h1 class="cam-locked-title">{{ title }}</h1>
    <p class="cam-locked-text" data-testid="no-access-body">{{ body }}</p>
    <p v-if="needed" class="cam-locked-text" data-testid="no-access-needed">{{ needed }}</p>
    <p v-if="role" class="cam-locked-text" data-testid="no-access-role">{{ t("lockedPage.yourRole", { role }) }}</p>
    <p v-if="who" class="cam-locked-text" data-testid="no-access-who">{{ who }}</p>
    <div class="cam-locked-actions"><slot name="actions" /></div>
  </div>
</template>
