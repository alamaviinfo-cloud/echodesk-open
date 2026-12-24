<script setup lang="ts">
import { computed } from "vue";
import { SlidersHorizontal } from "lucide-vue-next";
import OrphanCustomFields from "~/components/orphans/custom/OrphanCustomFields.vue";

// The organization's own fields for child files and households.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const charity = useCharity();
const charityId = computed(() => charity.current.value?.id ?? "");
usePageTitle(computed(() => t("orphans.links.fields")));
</script>

<template>
  <div>
    <PageHeader :title="t('orphans.links.fields')" :icon="SlidersHorizontal" back-to="/orphans" :back-label="t('orphans.title')" />
    <OrphanCustomFields v-if="charityId" :key="charityId" />
  </div>
</template>
