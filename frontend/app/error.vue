<script setup lang="ts">
import type { NuxtError } from "#app";
import { statusPageKind } from "~/utils/statusPage";
import { useBrand } from "~/composables/useBrand";

/**
 * 404, no permission, error. It can render before the organization (or the session) is known, so it reads neither.
 */
const props = defineProps<{ error: NuxtError }>();
// The tab title says the reason in the page's own language, not Nuxt's "404 - Page not found | Nuxt".
const { t } = useI18n();
const { name: productName } = useBrand();
useHead({ title: () => `${t(`ui.cam.status.${statusPageKind(props.error.statusCode)}.title`)} | ${productName.value}` }, { tagPriority: "high" });
const home = () => clearError({ redirect: "/" });
const go = (to: string) => clearError({ redirect: to });
</script>

<template>
  <CamStatusPage :status-code="props.error.statusCode" :home="home" :go="go" />
</template>
