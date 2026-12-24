<script setup lang="ts">
import { RotateCcw, Undo2 } from "lucide-vue-next";
import type { ChangeAction, ChangeEntry } from "~/types/history";
import { entryName, modelLabel, recordRoute } from "~/utils/history";

// One change: what happened to which record, its fields, and undo.
// `compact`: inside a multi-change step whose header already says who/when.
// `showRoot`: name (and link) the record this belongs under (off inside a record's own drawer).
const props = defineProps<{
  entry: ChangeEntry;
  compact?: boolean;
  showRoot?: boolean;
  busy?: boolean;
  /** Another undo is running. */
  disabled?: boolean;
  /** The glass design's panel puts a lone change's undo in its foot. */
  hideUndo?: boolean;
}>();

const emit = defineEmits<{ revert: [entry: ChangeEntry] }>();

const ACTION_VARIANTS: Record<ChangeAction, "success" | "info" | "danger" | "warning"> = {
  create: "success", update: "info", delete: "danger", restore: "warning",
};

const { t, te } = useI18n();
const fmt = useFormat();

const recordType = computed(() => modelLabel(props.entry.model, t, te));
const recordName = computed(() => entryName(props.entry, t, te));
const root = computed(() => props.entry.root);
const isRoot = computed(() => root.value.model === props.entry.model && root.value.id === props.entry.object_id);
const rootLink = computed(() => (props.showRoot ? recordRoute(root.value.model, root.value.id) : null));
const showRootLine = computed(() => props.showRoot && !isRoot.value && !!root.value.id);
const revertedText = computed(() => {
  const when = fmt.dateTime(props.entry.reverted_at);
  const by = props.entry.reverted_by?.name;
  return by ? t("history.revertedBy", { name: by, when }) : t("history.reverted", { when });
});
</script>

<template>
  <article class="space-y-2" data-testid="history-entry">
    <div class="flex flex-wrap items-start justify-between gap-2">
      <div class="min-w-0 flex-1 space-y-1">
        <HistoryEntryMeta v-if="!compact" :entry="entry" />
        <p class="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
          <UiBadge :variant="ACTION_VARIANTS[entry.action]" data-testid="history-action">{{ t(`history.actionDone.${entry.action}`) }}</UiBadge>
          <span class="text-slate-600">{{ recordType }}</span>
          <NuxtLink
            v-if="isRoot && rootLink"
            :to="rootLink"
            class="break-words font-medium text-primary-700 hover:underline"
            data-testid="history-record-link"
          >{{ recordName }}</NuxtLink>
          <span v-else class="break-words font-medium text-slate-900">{{ recordName }}</span>
        </p>
        <p v-if="showRootLine" class="text-xs text-slate-600" data-testid="history-root">
          {{ modelLabel(root.model, t, te) }}:
          <NuxtLink v-if="rootLink" :to="rootLink" class="font-medium text-primary-700 hover:underline" data-testid="history-root-link">
            {{ root.repr || t("history.noName") }}
          </NuxtLink>
          <span v-else class="font-medium text-slate-800">{{ root.repr || t("history.noName") }}</span>
        </p>
      </div>
      <UiButton
        v-if="entry.can_revert && !hideUndo"
        variant="outline"
        size="sm"
        :loading="busy"
        :disabled="disabled"
        data-testid="history-undo"
        @click="emit('revert', entry)"
      >
        <Undo2 v-if="!busy" class="size-4" aria-hidden="true" /> {{ t("history.undo") }}
        <span class="sr-only">— {{ recordType }} {{ recordName }}</span>
      </UiButton>
    </div>
    <HistoryChanges :entry="entry" />
    <p v-if="entry.reverted_at" class="flex items-center gap-1.5 text-xs text-slate-600" data-testid="history-reverted">
      <RotateCcw class="size-3.5 shrink-0" aria-hidden="true" /> {{ revertedText }}
    </p>
  </article>
</template>
