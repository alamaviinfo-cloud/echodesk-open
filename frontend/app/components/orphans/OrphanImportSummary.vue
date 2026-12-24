<script setup lang="ts">
import { computed } from "vue";
import type { ImportPreview } from "~/types/orphans";

// The preview's numbers: rows, ready rows, rows with errors, duplicates (in the system / twice in the file), households.
// Update mode adds "to update" and "unchanged" (rows naming an existing file).
const props = defineProps<{ summary: ImportPreview["summary"]; update?: boolean }>();

const { t } = useI18n();
const fmt = useFormat();
type Tile = { key: keyof ImportPreview["summary"]; tone?: "problem" | "waiting" | "done" };
const TILES: Tile[] = [
  { key: "total" },
  { key: "valid", tone: "done" },
  { key: "errors", tone: "problem" },
  { key: "duplicates_existing", tone: "waiting" },
  { key: "duplicates_in_file", tone: "waiting" },
  { key: "households" },
];
// Literal class names, so the Tailwind scan finds them.
const TONE: Record<NonNullable<Tile["tone"]>, string> = { problem: "text-v2-problem", waiting: "text-v2-waiting", done: "text-v2-done" };
const UPDATE_TILES: Tile[] = [{ key: "to_create", tone: "done" }, { key: "to_update", tone: "done" }, { key: "unchanged" }];
const tiles = computed(() => (props.update ? [...TILES, ...UPDATE_TILES] : TILES).map((tile) => ({ ...tile, value: props.summary[tile.key], toneClass: tile.tone && props.summary[tile.key] ? TONE[tile.tone] : "text-v2-strong" })));
</script>

<template>
  <dl class="grid grid-cols-2 gap-v2-8 sm:grid-cols-3 lg:grid-cols-6" data-testid="orphan-import-summary">
    <div v-for="tile in tiles" :key="tile.key" class="rounded-v2-md border border-v2-border bg-v2-surface px-v2-12 py-v2-8" :data-testid="`import-summary-${tile.key}`">
      <dt class="text-v2-caption text-v2-muted">{{ t(`orphans.import.summary.${tile.key}`) }}</dt>
      <dd class="text-v2-title font-v2-strong tabular-nums" :class="tile.toneClass">{{ fmt.number(tile.value) }}</dd>
    </div>
  </dl>
</template>
