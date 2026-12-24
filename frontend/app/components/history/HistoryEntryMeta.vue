<script setup lang="ts">
import { FileUp, Settings2, Undo2, type LucideIcon } from "lucide-vue-next";
import type { ChangeEntry, ChangeSource } from "~/types/history";
import { actorName, sourceBadge } from "~/utils/history";

// Who changed it, when, and through what (import, undo…).
const props = defineProps<{ entry: ChangeEntry }>();

const DAY_MS = 86_400_000;
const SOURCE_ICONS: Partial<Record<ChangeSource, LucideIcon>> = {
  import: FileUp, system: Settings2, revert: Undo2,
};

const { t, te } = useI18n();
const fmt = useFormat();

const badge = computed(() => sourceBadge(props.entry, t, te));
const icon = computed(() => SOURCE_ICONS[props.entry.source]);
// Today's changes read best as "3 hours ago"; older ones need the exact moment.
const when = computed(() => {
  const age = Date.now() - new Date(props.entry.created_at).getTime();
  return age < DAY_MS ? fmt.relative(props.entry.created_at) : fmt.dateTime(props.entry.created_at);
});
</script>

<template>
  <p class="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-sm text-slate-600" data-testid="history-meta">
    <span class="font-medium text-slate-900">{{ actorName(entry, t) }}</span>
    <span aria-hidden="true">·</span>
    <time :datetime="entry.created_at" :title="fmt.dateTime(entry.created_at)">{{ when }}</time>
    <UiBadge v-if="badge" :variant="badge.variant" data-testid="history-source">
      <component :is="icon" v-if="icon" class="size-3" aria-hidden="true" />
      {{ badge.label }}<template v-if="badge.detail"> · {{ badge.detail }}</template>
    </UiBadge>
  </p>
</template>
