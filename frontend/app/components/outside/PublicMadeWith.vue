<script setup lang="ts">
import { useBrand } from "~/composables/useBrand";

/** The small "made with <product>" line under a public page. */
const { t } = useI18n();
const brand = useBrand();
</script>

<template>
  <p class="mt-v2-24 text-center text-v2-caption text-v2-muted" data-testid="public-shell-made-with">{{ t("outside.public.poweredBy", { brand: brand.name.value }) }}</p>
</template>
