<script setup lang="ts">
import { inject, onUnmounted, provide, ref, watch } from "vue";
import { ArrowLeft, type LucideIcon } from "lucide-vue-next";
import { PAGE_BACK_STATE, SHELL_BACK_KEY, type PageBack } from "~/utils/pageBack";
import { PRIMARY_GROUP_KEY, createPrimaryGroup } from "~/utils/camPrimary";
import { usePageHeaderOnField } from "~/composables/usePageHeaderOnField";
import { usePageTitleAway } from "~/composables/usePageTitleAway";

const props = defineProps<{
  title: string;
  description?: string;
  /** A small line above the title (the section or the date). */
  eyebrow?: string;
  icon?: LucideIcon;
  /** Shows a back link above the title (on phones the app header's back arrow uses it). */
  backTo?: string;
  backLabel?: string;
}>();

const { t } = useI18n();
// Optional: unit tests (and any host without a router) just follow the link.
const router = typeof useRouter === "function" ? useRouter() : null;
const shellBack = inject(SHELL_BACK_KEY, false);

// Tell the phone header where "back" goes; only clear what this header wrote.
const pageBack = useState<PageBack | null>(PAGE_BACK_STATE, () => null);
watch(
  () => [props.backTo, props.backLabel] as const,
  ([to, label]) => (pageBack.value = to ? { to, label } : null),
  { immediate: true },
);
onUnmounted(() => {
  if (pageBack.value && pageBack.value.to === props.backTo) pageBack.value = null;
});

// Prefer real history so the list comes back with its filters, scroll and page;
// the link target is the fallback for direct visits (shared links, new tabs).
function goBack(event: MouseEvent) {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) return;
  if (router && typeof window !== "undefined" && window.history.state?.back) {
    event.preventDefault();
    router.back();
  }
}

// The glass title block, and one primary action among the header's buttons.
const root = ref<HTMLElement | null>(null);
provide(PRIMARY_GROUP_KEY, createPrimaryGroup(root));
// the header that opens the sheet sits on the light field above it (from `lg`, CSS).
const onField = usePageHeaderOnField(root);
// the large title: while this title is on screen the top bar leaves its own copy out; once it has
// scrolled away the bar says it (CSS, `cam.css` → `.cam-page-header--away`).
const titleEl = ref<HTMLElement | null>(null);
const titleAway = usePageTitleAway(titleEl, onField);
</script>

<template>
  <div ref="root" class="cam-page-header" :class="{ 'cam-page-header--field': onField, 'cam-page-header--away': onField && titleAway }">
    <NuxtLink
      v-if="backTo"
      :to="backTo"
      @click="goBack"
      class="cam-page-back items-center" :class="shellBack ? 'hidden lg:inline-flex' : 'inline-flex'"
    >
      <ArrowLeft class="cam-page-back-icon size-4" /> {{ backLabel || t("common.back") }}
    </NuxtLink>
    <div class="cam-page-head">
      <div class="flex min-w-0 items-center gap-3">
        <div v-if="icon" class="cam-page-icon grid shrink-0 place-items-center" aria-hidden="true">
          <component :is="icon" class="size-5" />
        </div>
        <div class="min-w-0">
          <p v-if="eyebrow" class="cam-page-eyebrow">{{ eyebrow }}</p>
          <h1 ref="titleEl" class="cam-page-title">{{ title }}</h1>
          <p v-if="description || $slots.meta" class="cam-page-meta"><slot name="meta">{{ description }}</slot></p>
        </div>
      </div>
      <div v-if="$slots.actions" class="cam-page-actions">
        <slot name="actions" />
      </div>
    </div>
  </div>
</template>
