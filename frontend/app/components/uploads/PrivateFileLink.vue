<script setup lang="ts">
import { usePrivateFileOpen } from "~/composables/usePrivateFileOpen";

/**
 * The link to an uploaded file (files, task attachments, documents, signatures). Expiring per-viewer links are
 * refreshed through `refresh` before they open. Classes land on the link.
 */
const props = withDefaults(
  defineProps<{
    href: string;
    refresh?: () => Promise<string | null | undefined>;
    newTab?: boolean;
  }>(),
  { refresh: undefined, newTab: true },
);

const { t } = useI18n();
const { href: link, opening, onOpen } = usePrivateFileOpen({
  href: () => props.href,
  refresh: props.refresh ? () => props.refresh!() : undefined,
});
</script>

<template>
  <a
    :href="link"
    :target="newTab ? '_blank' : undefined"
    rel="noopener"
    :aria-busy="opening || undefined"
    data-testid="private-file-link"
    @click="onOpen($event, newTab)"
  >
    <slot />
    <UiSpinner v-if="opening" class="size-3 shrink-0" />
    <span v-if="newTab" class="sr-only">{{ t("uploads.opensInNewTab") }}</span>
  </a>
</template>
