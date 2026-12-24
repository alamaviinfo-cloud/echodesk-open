<script setup lang="ts">
import { FileText } from "lucide-vue-next";
import PrivateFileLink from "~/components/uploads/PrivateFileLink.vue";

/** One file of a person on the card's "Documents" tab. `href` "" = the server gave this viewer no link. */
export interface PersonDocumentItem {
  id: string;
  title: string;
  meta?: string;
  href: string;
  refresh?: () => Promise<string | null>;
}

/**
 * The person's page "Documents" list for a kind whose documents come with its record: name, a line of detail, and the
 * file through `PrivateFileLink` (per-viewer links expire, so `refresh` reads the record again before opening).
 */
defineProps<{ items: PersonDocumentItem[] }>();
const { t } = useI18n();
</script>

<template>
  <EmptyState v-if="!items.length" :icon="FileText" :title="t('people.documents.empty')" :description="t('people.documents.emptyHint')" />
  <ul v-else class="divide-y divide-border rounded-v2-md border border-border bg-card" data-testid="person-documents">
    <li v-for="item in items" :key="item.id" class="flex flex-wrap items-center gap-x-v2-12 gap-y-v2-4 px-v2-16 py-v2-12" data-testid="person-document">
      <FileText class="size-4 shrink-0 text-v2-muted" aria-hidden="true" />
      <div class="min-w-0 flex-1">
        <PrivateFileLink v-if="item.href" :href="item.href" :refresh="item.refresh" class="truncate font-medium underline">{{ item.title }}</PrivateFileLink>
        <span v-else class="truncate font-medium" data-testid="person-document-nolink">{{ item.title }}</span>
        <p v-if="item.meta" class="truncate text-v2-caption text-v2-muted">{{ item.meta }}</p>
      </div>
    </li>
  </ul>
</template>
