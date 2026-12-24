<script setup lang="ts">
import { ArrowRight } from "lucide-vue-next";
import type { FieldChange } from "~/types/history";
import { changeSides } from "~/utils/history";
import { diffWords } from "~/utils/textDiff";

// One field's change: short values as "old → new", long text as a word diff.
// `single`: a created or deleted record, where only one side has a value.
// `model`: the entry's "app.Model", so choice values show their labels.
const props = defineProps<{ change: FieldChange; single?: boolean; model?: string }>();

const { t, te, locale } = useI18n();
const fmt = useFormat();

const sides = computed(() =>
  changeSides(props.change, {
    t, te, model: props.model,
    date: (value) => fmt.date(value),
    dateTime: (value) => fmt.dateTime(value),
    time: (value) => (locale.value === "tr" ? value.slice(0, 5).replace(":", ".") : value.slice(0, 5)),
    number: (value) => fmt.number(value, 0, 2),
  }),
);
const asText = (value: unknown) => (typeof value === "string" ? value : "");
const segments = computed(() =>
  sides.value.long && !props.single ? diffWords(asText(props.change.old), asText(props.change.new)) : [],
);
const onlyValue = computed(() => (props.change.new === null || props.change.new === undefined ? sides.value.old : sides.value.new));
</script>

<template>
  <p
    v-if="single"
    class="break-words text-slate-900"
    :class="sides.long && 'line-clamp-4 whitespace-pre-line'"
    data-testid="history-value"
  >{{ onlyValue }}</p>
  <p
    v-else-if="segments.length"
    class="whitespace-pre-line break-words rounded-lg bg-slate-50 px-2.5 py-2 leading-relaxed text-slate-800"
    data-testid="history-diff"
  >
    <template v-for="(segment, index) in segments" :key="index">
      <ins v-if="segment.type === 'added'" class="rounded-sm bg-emerald-100 text-emerald-900 no-underline">{{ segment.text }}</ins>
      <del v-else-if="segment.type === 'removed'" class="rounded-sm bg-red-100 text-red-800 line-through">{{ segment.text }}</del>
      <span v-else>{{ segment.text }}</span>
    </template>
  </p>
  <p v-else class="flex flex-wrap items-center gap-x-1.5 break-words" data-testid="history-value">
    <span class="text-slate-600" data-testid="history-old">{{ sides.old }}</span>
    <ArrowRight class="size-3.5 shrink-0 text-slate-500" aria-hidden="true" />
    <span class="sr-only">{{ t("history.newValue") }}</span>
    <span class="font-medium text-slate-900" data-testid="history-new">{{ sides.new }}</span>
  </p>
</template>
