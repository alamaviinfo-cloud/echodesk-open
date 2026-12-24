<script setup lang="ts">
import { Globe } from "lucide-vue-next";

// The languages a public form can be read in, each by its own name; the form's own comes first.
defineProps<{ languages: string[]; current: string; busy?: boolean }>();
const emit = defineEmits<{ select: [lang: string] }>();
const { t } = useI18n();
</script>

<template>
  <div class="inline-flex items-center gap-1 rounded-full border border-v2-border bg-v2-surface p-1" role="group" :aria-label="t('apply.formLanguage')" data-testid="apply-languages">
    <Globe class="ms-1.5 size-4 text-v2-muted" aria-hidden="true" />
    <button
      v-for="lang in languages"
      :key="lang"
      type="button"
      class="rounded-full px-2.5 py-1 text-v2-caption font-v2-strong transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [@media(pointer:coarse)]:px-3.5 [@media(pointer:coarse)]:py-2.5"
      :class="current === lang ? 'bg-v2-brand text-v2-on-brand' : 'text-v2-muted hover:bg-v2-subtle'"
      :aria-pressed="current === lang"
      :disabled="busy"
      :lang="lang"
      :data-testid="`apply-language-${lang}`"
      @click="emit('select', lang)"
    >
      {{ t(`applications.languages.${lang}`) }}
    </button>
  </div>
</template>
