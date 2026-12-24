<script setup lang="ts">
// Keep <html lang> in sync with the active locale so CSS casing (e.g. Tailwind
// `uppercase`) uses Turkish rules for tr: "Kişi" -> "KİŞİ", not "KIŞI".
import { useBrand } from "~/composables/useBrand";
import { useLocaleDir } from "~/composables/useLocaleDir";

const { locale } = useI18n();
// Arabic reads right to left: <html dir> follows the locale, and logical utilities (ms/me/ps/pe/start/end) flip.
const dir = useLocaleDir();
const { name: appName, shortName: appShortName } = useBrand();
// Pages name themselves via usePageTitle; inside the app shell AppHeader refines
// this (section fallback), outside it (sign-in, invitation, public forms) this applies.
const pageTitle = useState<string>("page:title", () => "");
useHead({
  title: computed(() => pageTitle.value || ""),
  htmlAttrs: { lang: locale, dir },
  // Every page names itself via usePageTitle; the tab reads "Tasks · <product name>".
  titleTemplate: (title?: string) => (title ? `${title} · ${appName.value}` : appName.value),
  // Same names as the static head in nuxt.config, now from the configured brand.
  meta: [
    { name: "application-name", content: appName },
    { name: "apple-mobile-web-app-title", content: appShortName },
  ],
});
</script>

<template>
  <NuxtLayout>
    <NuxtPage />
  </NuxtLayout>
  <ClientOnly>
    <ToastContainer />
    <UiConfirmHost />
  </ClientOnly>
</template>
