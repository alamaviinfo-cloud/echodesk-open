<script setup lang="ts">
import HomePage from "~/components/home/HomePage.vue";

definePageMeta({ middleware: "auth" });

const { t } = useI18n();
// The page is keyed by it: a switch starts from an empty page, never from another organization's tasks.
const charity = useCharity();
usePageTitle(computed(() => t("home.title")));
</script>

<template>
  <HomePage :key="charity.current.value?.id" />
</template>
