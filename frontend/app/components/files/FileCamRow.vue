<script setup lang="ts">
import { computed } from "vue";
import { AlarmClock, Lock, ShieldAlert } from "lucide-vue-next";
import type { CharityFile } from "~/types";
import type { RecordPanel } from "~/composables/useRecordPanel";
import { fileExpiryDays, fileExpiryFamily, fileMimeIcon } from "~/utils/fileDisplay";
import FileSize from "./FileSize.vue";

/**
 * One file of `/files` as a row on the sheet (a row card on phones: the name link covers the row). The name opens
 * the file beside the list (`?item=`); the file itself opens from the panel. The checkbox sits above the link.
 */
const props = defineProps<{
  file: CharityFile;
  panel: RecordPanel;
  selectable?: boolean;
  selected: boolean;
}>();

const emit = defineEmits<{ toggle: [] }>();

const { t } = useI18n();
const fmt = useFormat();

const current = computed(() => props.panel.id.value === props.file.id);
const mimeIcon = computed(() => fileMimeIcon(props.file.mime_type));
const expiryDays = computed(() => fileExpiryDays(props.file));
const expiryLabel = computed(() =>
  expiryDays.value !== null && expiryDays.value < 0 ? t("files.expired") : `${t("files.expiresAt")}: ${fmt.date(props.file.expires_at)}`,
);
const meta = computed(() =>
  [props.file.folder_name, props.file.uploaded_by_name, fmt.date(props.file.created_at)]
    .filter(Boolean)
    .join(" · "),
);
const hasChips = computed(() => props.file.consent_missing || !!props.file.expires_at);
</script>

<template>
  <li
    data-testid="file-cam-row"
    :data-row-key="file.id"
    :data-panel-current="current || undefined"
    class="relative flex items-start gap-v2-12 rounded-v2-md px-v2-8 py-v2-12 transition-colors duration-150 hover:bg-v2-subtle"
    :class="current ? 'bg-v2-brand-soft' : ''"
  >
    <input
      v-if="selectable"
      type="checkbox"
      data-testid="select-row"
      class="relative z-10 mt-v2-8 size-4 shrink-0 accent-v2-brand"
      :checked="selected"
      :aria-label="file.name"
      @change="emit('toggle')"
    />
    <span class="grid size-9 shrink-0 place-items-center rounded-v2-md bg-v2-subtle text-v2-muted" aria-hidden="true">
      <component :is="mimeIcon" class="size-4" />
    </span>
    <div class="min-w-0 flex-1">
      <NuxtLink
        :to="panel.hrefFor(file.id)"
        :aria-current="current ? 'true' : undefined"
        data-testid="file-cam-open"
        class="block break-words text-v2-body font-v2-strong text-v2-strong after:absolute after:inset-0 after:rounded-v2-md after:content-[''] hover:underline focus-visible:outline-none focus-visible:after:ring-2 focus-visible:after:ring-ring"
      >
        {{ file.name }}
        <template v-if="file.is_sensitive">
          <Lock class="ms-v2-4 inline size-3 text-v2-waiting" aria-hidden="true" /><span class="sr-only">{{ t("files.sensitive") }}</span>
        </template>
      </NuxtLink>
      <p class="mt-v2-4 text-v2-body-sm text-v2-muted">
        <FileSize :bytes="file.size" class="tabular-nums" /> · {{ meta }}
      </p>
      <div v-if="hasChips" class="relative z-10 mt-v2-8 flex flex-wrap items-center gap-v2-8">
        <UiStatusBadge v-if="file.consent_missing" family="problem" :icon="ShieldAlert" :label="t('files.consentMissing')" data-testid="consent-chip" />
        <UiStatusBadge v-if="file.expires_at" :family="fileExpiryFamily(expiryDays)" :icon="AlarmClock" :label="expiryLabel" data-testid="expiry-chip" />
      </div>
    </div>
  </li>
</template>
