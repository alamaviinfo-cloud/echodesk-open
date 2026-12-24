<script setup lang="ts">
import { camRailFromMenu } from "~/utils/camRail";
import { useBrand } from "~/composables/useBrand";

/** The app's rail on desktop: the same entries the person gets from the menu (`useMenu`), never filtered further. */
const { t } = useI18n();
const charity = useCharity();
const { menu, active } = useMenu();

const entries = computed(() => camRailFromMenu(menu.value));
const current = computed(() => active.value?.item.to ?? null);

const brand = useBrand();
const brandName = computed(() => charity.current.value?.name || brand.name.value);
</script>

<template>
  <CamRail :entries="entries" :current="current" :label="t('nav.label')" :brand-name="brandName" :product-name="brand.name.value" />
</template>
