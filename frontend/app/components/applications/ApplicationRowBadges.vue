<script setup lang="ts">
import { FileClock, Languages } from "lucide-vue-next";
import { isLang } from "~/utils/applicationTranslations";

// Small notes on an application row: filled in another language than the screen's, documents asked for that have not
// come yet.
const props = defineProps<{ language?: string; documentsRequested?: boolean }>();

const { t, locale } = useI18n();
const otherLanguage = computed(() => (isLang(props.language) && props.language !== locale.value ? props.language : ""));
</script>

<template>
  <span v-if="otherLanguage || documentsRequested" class="inline-flex flex-wrap items-center gap-1" data-testid="application-badges">
    <UiBadge v-if="otherLanguage" data-testid="badge-language" :lang="otherLanguage"><Languages class="size-3" aria-hidden="true" /> {{ t(`applications.languages.${otherLanguage}`) }}</UiBadge>
    <UiBadge v-if="documentsRequested" variant="warning" data-testid="badge-documents"><FileClock class="size-3" aria-hidden="true" /> {{ t("applications.badges.documents") }}</UiBadge>
  </span>
</template>
