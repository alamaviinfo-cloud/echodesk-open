<script setup lang="ts">
import { onMounted } from "vue";
import ApplyShell from "~/components/apply/ApplyShell.vue";
import { useUnsubscribe } from "~/composables/useUnsubscribe";

// Public (no login): stop an organization's reminder e-mails from the link at the bottom of one.
definePageMeta({ layout: false });

const { t } = useI18n();
const route = useRoute();
const { info, state, problem, busy, load, confirm } = useUnsubscribe(String(route.params.token ?? ""));
useHead({ title: computed(() => t("unsubscribe.title")) });

onMounted(load);
</script>

<template>
  <ApplyShell :charity-name="info?.charity_name">
    <UiCard class="space-y-4 p-5 sm:p-6" data-testid="unsubscribe-card">
      <UiSkeletonList v-if="state === 'loading'" :rows="2" variant="list" />
      <template v-else-if="state === 'notFound'">
        <h1 class="cam-public-title">{{ t("unsubscribe.notFoundTitle") }}</h1>
        <p class="cam-public-lede">{{ t("unsubscribe.notFound") }}</p>
      </template>
      <UiErrorState v-else-if="state === 'error'" compact :message="t(problem)" @retry="load" />
      <template v-else-if="state === 'done' && info">
        <UiStatusRing family="done" class="cam-public-ring cam-state--done" />
        <h1 class="cam-public-title" data-testid="unsubscribe-done">{{ t("unsubscribe.doneTitle") }}</h1>
        <p class="cam-public-lede">{{ t("unsubscribe.done", { name: info.charity_name }) }}</p>
      </template>
      <template v-else-if="info">
        <h1 class="cam-public-title">{{ t("unsubscribe.title") }}</h1>
        <p class="cam-public-lede">{{ t("unsubscribe.question", { name: info.charity_name }) }}</p>
        <UiButton class="w-full sm:w-auto" :loading="busy" data-testid="unsubscribe-confirm" @click="confirm">{{ t("unsubscribe.confirm") }}</UiButton>
        <p v-if="problem" class="text-sm text-red-700" role="alert" data-testid="unsubscribe-problem">{{ t(problem) }}</p>
      </template>
    </UiCard>
  </ApplyShell>
</template>
