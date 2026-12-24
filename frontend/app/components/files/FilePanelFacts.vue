<script setup lang="ts">
import { computed } from "vue";
import { ExternalLink, Lock } from "lucide-vue-next";
import type { CharityFile } from "~/types";
import { fileExpiryDays, fileExpiryFamily, fileMimeIcon } from "~/utils/fileDisplay";
import { useFileRowOpen } from "~/composables/useFileRowOpen";
import FileSize from "./FileSize.vue";

/** The panel's preview block, which opens the file, and its facts. */
const props = defineProps<{ file: CharityFile}>();

const { t } = useI18n();
const fmt = useFormat();

const mimeIcon = computed(() => fileMimeIcon(props.file.mime_type));
const { href, opening, onOpen } = useFileRowOpen(() => props.file);
const expiryDays = computed(() => fileExpiryDays(props.file));
const expiryLabel = computed(() => (expiryDays.value !== null && expiryDays.value < 0 ? t("files.expired") : fmt.date(props.file.expires_at)));
const FACT = "grid grid-cols-[8rem_1fr] gap-v2-8 py-v2-8";
</script>

<template>
  <div class="space-y-v2-16" data-testid="file-panel-facts">
    <div class="flex items-start gap-v2-12 rounded-v2-lg border border-v2-border bg-v2-subtle p-v2-16">
      <span class="grid size-12 shrink-0 place-items-center rounded-v2-md bg-v2-surface text-v2-muted" aria-hidden="true">
        <component :is="mimeIcon" class="size-6" />
      </span>
      <div class="min-w-0 flex-1 space-y-v2-8">
        <p class="break-words text-v2-title-sm font-v2-strong text-v2-strong" data-testid="file-panel-name">
          {{ file.name }}
          <template v-if="file.is_sensitive"><Lock class="ms-v2-4 inline size-3 text-v2-waiting" aria-hidden="true" /><span class="sr-only">{{ t("files.sensitive") }}</span></template>
        </p>
        <a
          :href="href"
          target="_blank"
          rel="noopener"
          :aria-busy="opening || undefined"
          data-testid="file-panel-open"
          class="inline-flex items-center gap-v2-4 text-v2-body-sm font-v2-strong text-v2-brand-text hover:underline"
          @click="onOpen($event)"
        >
          {{ t("files.cam.openFile") }} <ExternalLink class="size-4" aria-hidden="true" />
        </a>
      </div>
    </div>

    <dl class="divide-y divide-v2-border text-v2-body">
      <div :class="FACT"><dt class="text-v2-muted">{{ t("files.size") }}</dt><dd class="tabular-nums text-v2-text"><FileSize :bytes="file.size" /></dd></div>
      <div v-if="file.folder_name" :class="FACT"><dt class="text-v2-muted">{{ t("files.folder") }}</dt><dd class="text-v2-text">{{ file.folder_name }}</dd></div>
      <div v-if="file.tags.length" :class="FACT"><dt class="text-v2-muted">{{ t("files.tags") }}</dt><dd class="text-v2-text">{{ file.tags.join(", ") }}</dd></div>
      <div v-if="file.expires_at" :class="FACT">
        <dt class="text-v2-muted">{{ t("files.expiresAt") }}</dt>
        <dd><UiStatusBadge :family="fileExpiryFamily(expiryDays)" :label="expiryLabel" /></dd>
      </div>
      <div :class="FACT">
        <dt class="text-v2-muted">{{ t("files.uploadedBy") }}</dt>
        <dd class="text-v2-text">{{ file.uploaded_by_name }} · <time :datetime="file.created_at">{{ fmt.date(file.created_at) }}</time></dd>
      </div>
      <div v-if="file.is_sensitive" :class="FACT"><dt class="text-v2-muted">{{ t("files.sensitive") }}</dt><dd class="text-v2-text">{{ t("common.yes") }}</dd></div>
    </dl>
  </div>
</template>
