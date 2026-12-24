<script setup lang="ts">
import { Lock } from "lucide-vue-next";
import type { ChangeEntry } from "~/types/history";
import { fieldLabel } from "~/utils/fieldLabel";

// The fields an entry touched. A created/deleted record lists all its values,
// so long lists start collapsed. Sensitive fields only say that they changed.
const props = defineProps<{ entry: ChangeEntry }>();

const LIMIT = 6;
const { t, te } = useI18n();
const expanded = ref(false);

const single = computed(() => !props.entry.soft && (props.entry.action === "create" || props.entry.action === "delete"));
const total = computed(() => props.entry.changes.length + props.entry.hidden_fields.length);
const changes = computed(() => (expanded.value ? props.entry.changes : props.entry.changes.slice(0, LIMIT)));
const hidden = computed(() => {
  const room = expanded.value ? Infinity : Math.max(0, LIMIT - changes.value.length);
  return props.entry.hidden_fields.slice(0, room);
});
const label = (field: string) => fieldLabel(field, t, te);
</script>

<template>
  <div v-if="total">
    <dl class="space-y-1.5 text-sm">
      <div
        v-for="change in changes"
        :key="change.field"
        class="grid gap-x-3 gap-y-0.5 sm:grid-cols-[minmax(7rem,11rem)_minmax(0,1fr)]"
        data-testid="history-change"
      >
        <dt class="text-slate-600">{{ label(change.field) }}</dt>
        <dd class="min-w-0"><HistoryValueDiff :change="change" :single="single" :model="entry.model" /></dd>
      </div>
      <div
        v-for="field in hidden"
        :key="`hidden:${field}`"
        class="grid gap-x-3 gap-y-0.5 sm:grid-cols-[minmax(7rem,11rem)_minmax(0,1fr)]"
        data-testid="history-hidden"
      >
        <dt class="text-slate-600">{{ label(field) }}</dt>
        <dd class="flex items-center gap-1.5 text-slate-700">
          <Lock class="size-3.5 shrink-0 text-slate-500" aria-hidden="true" /> {{ t("history.hiddenChanged") }}
        </dd>
      </div>
    </dl>
    <button
      v-if="total > LIMIT"
      type="button"
      class="mt-1.5 rounded text-xs font-medium text-primary-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      :aria-expanded="expanded"
      data-testid="history-fields-toggle"
      @click="expanded = !expanded"
    >
      {{ expanded ? t("history.showLess") : t("history.showAllFields", { n: total }, total) }}
    </button>
  </div>
</template>
