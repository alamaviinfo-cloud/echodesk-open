<script setup lang="ts">
// The organisation's name and logo at the top of every public page, so people
// opening a link from a poster or message can see who is asking for their data.
const props = defineProps<{
  name: string;
  logoUrl?: string;
}>();

const { t, locale } = useI18n();
const logoFailed = ref(false);

const initial = computed(() => props.name.trim().charAt(0).toLocaleUpperCase(locale.value) || "?");
</script>

<template>
  <div class="mb-4 flex items-center gap-3" data-testid="public-brand">
    <img
      v-if="logoUrl && !logoFailed"
      :src="logoUrl"
      :alt="t('publicPage.logoAlt', { name })"
      class="size-12 shrink-0 rounded-xl border border-border bg-logo-surface object-contain p-1"
      @error="logoFailed = true"
    />
    <span
      v-else
      class="grid size-12 shrink-0 place-items-center rounded-xl bg-primary-100 text-lg font-bold text-primary-700"
      aria-hidden="true"
    >{{ initial }}</span>
    <p class="min-w-0 text-base font-semibold leading-snug text-slate-800">{{ name }}</p>
  </div>
</template>
