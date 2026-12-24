<script setup lang="ts">
import { useFilesPage } from "~/composables/useFilesPage";
import FilesCamLayout from "~/components/files/FilesCamLayout.vue";

definePageMeta({ middleware: "auth" });

const { t } = useI18n();
usePageTitle(computed(() => t("files.title")));

const page = useFilesPage();
</script>

<template>
  <FilesCamLayout :page="page" />
</template>
