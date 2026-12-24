<script setup lang="ts">
import type { UiLocale } from "~/utils/uiLocales";
import { Globe } from "lucide-vue-next";

// Compact language toggle for screens outside the app shell (login, public pages): it only switches this
// browser. Inside the signed-in app (`account`) the choice is saved on the account instead.
const props = defineProps<{ account?: boolean }>();
const { t, locale, locales, setLocale } = useI18n();
const accountLocale = props.account ? useAccountLocale() : null;
const pick = (code: UiLocale) => (accountLocale ? accountLocale.choose(code) : setLocale(code));
const options = computed(() => locales.value as Array<{ code: UiLocale; name?: string }>);
// Each language by its own name: someone who does not read Latin letters still finds 'العربية'.
const NATIVE: Record<string, string> = { en: "English", tr: "Türkçe", ar: "العربية" };
</script>

<template>
  <div class="inline-flex items-center gap-1 rounded-full border border-border bg-card p-1 shadow-sm" role="group" :aria-label="t('common.language')">
    <Globe class="ms-1.5 size-4 text-muted-foreground" aria-hidden="true" />
    <button
      v-for="loc in options"
      :key="loc.code"
      type="button"
      class="rounded-full px-2.5 py-1 text-xs font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [@media(pointer:coarse)]:px-3.5 [@media(pointer:coarse)]:py-2.5 [@media(pointer:coarse)]:text-sm"
      :class="locale === loc.code ? 'bg-primary-600 text-white' : 'text-muted-foreground hover:bg-muted'"
      :aria-pressed="locale === loc.code"
      :lang="loc.code"
      @click="pick(loc.code)"
    >
      {{ NATIVE[loc.code] ?? loc.name ?? loc.code.toUpperCase() }}
    </button>
  </div>
</template>
