<script setup lang="ts">
import type { RouteLocationRaw } from "vue-router";
import type { ChangeAction, HistoryStep } from "~/types/history";
import type { StatusFamily } from "~/utils/status";
import { actorName, entryName, modelLabel } from "~/utils/history";
import { fieldLabel } from "~/utils/fieldLabel";

/**
 * One step of the history as a one-line summary (two lines on a phone, as a row card): what happened to which
 * record, which fields, who and when. The whole diff and the undo are in the panel the row opens.
 */
const props = defineProps<{ step: HistoryStep; href: RouteLocationRaw; current: boolean }>();

const ACTION_FAMILY: Record<ChangeAction, StatusFamily> = { create: "done", update: "active", delete: "problem", restore: "waiting" };

const { t, te } = useI18n();
const fmt = useFormat();

const first = computed(() => props.step.entries[0]!);
const more = computed(() => props.step.entries.length - 1);
const name = computed(() => entryName(first.value, t, te));
const fields = computed(() =>
  [...first.value.changes.map((change) => change.field), ...first.value.hidden_fields]
    .slice(0, 3)
    .map((field) => fieldLabel(field, t, te))
    .join(", "),
);
const reverted = computed(() => props.step.entries.every((entry) => entry.reverted_at));
</script>

<template>
  <NuxtLink
    :to="href"
    :aria-current="current ? 'true' : undefined"
    class="flex flex-col gap-v2-4 rounded-v2-md px-v2-8 py-v2-12 transition-colors duration-150 hover:bg-v2-subtle focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring md:flex-row md:items-center md:gap-v2-12"
    :class="current ? 'bg-v2-brand-soft' : ''"
    data-testid="history-cam-row"
  >
    <span class="flex min-w-0 flex-1 items-center gap-v2-8">
      <UiStatusBadge :family="ACTION_FAMILY[first.action]" :label="t(`history.actionDone.${first.action}`)" class="shrink-0" />
      <span class="shrink-0 text-v2-body-sm text-v2-muted">{{ modelLabel(first.model, t, te) }}</span>
      <bdi class="truncate text-v2-body font-v2-strong text-v2-strong">{{ name }}</bdi>
      <span v-if="fields" class="hidden truncate text-v2-body-sm text-v2-muted lg:inline">· {{ fields }}</span>
      <span v-if="more > 0" class="shrink-0 text-v2-body-sm text-v2-muted" data-testid="history-cam-more">{{ t("history.cam.more", { n: more }, more) }}</span>
    </span>
    <span class="flex shrink-0 items-center gap-v2-8 text-v2-body-sm text-v2-muted">
      <span v-if="reverted" class="font-v2-strong" data-testid="history-cam-reverted">{{ t("history.cam.reverted") }}</span>
      <bdi>{{ actorName(first, t) }}</bdi>
      <span aria-hidden="true">·</span>
      <time :datetime="first.created_at">{{ fmt.dateTime(first.created_at) }}</time>
    </span>
  </NuxtLink>
</template>
