<script setup lang="ts">
import UiSection from "~/components/ui/Section.vue";
import type { useRoleHistory } from "~/composables/useRoleHistory";
import { roleDisplayName } from "~/utils/permissions";
import { HISTORY_ACTIONS, type AccessHistoryEntry } from "~/utils/roleHistory";

/**
 * Who changed which role or membership, newest first, with a person filter. Shown only to those the server lets read
 * the whole organization (owner, `roles.assign`, `members.manage`); a 403 all the same hides it.
 */
const props = defineProps<{ history: ReturnType<typeof useRoleHistory> }>();

const { t } = useI18n();
const format = useFormat();
const known = new Set<string>(HISTORY_ACTIONS);
const { canRead, person, entries, members, state, hasMore, loadingMore, load, loadMore } = props.history;

const people = computed(() =>
  members.value
    .map((m) => ({ value: m.id, label: m.user_name || m.user_email }))
    .sort((a, b) => a.label.localeCompare(b.label)),
);
const firstLoad = computed(() => state.value === "idle" || (state.value === "loading" && !entries.value.length));
const refreshing = computed(() => state.value === "loading" && entries.value.length > 0);

function describe(entry: AccessHistoryEntry): string {
  const key = known.has(entry.action) ? entry.action : "other";
  return t(`roles.history.actions.${key}`, { name: entry.role_name ? roleDisplayName(entry.role_name, t) : "" });
}

const who = (entry: AccessHistoryEntry) => entry.actor_name || t("roles.history.system");
</script>

<template>
  <UiSection
    v-if="canRead && state !== 'forbidden'"
    id="role-history"
    :title="t('roles.history.title')"
    :description="t('roles.history.subtitle')"
    class="mt-v2-24"
    data-testid="role-history"
  >
    <UiSelect
      size="sm"
      class="mb-v2-12 sm:max-w-xs"
      :model-value="person"
      :options="people"
      :placeholder="t('roles.history.anyTarget')"
      :aria-label="t('roles.history.target')"
      data-testid="role-history-target"
      @update:model-value="person = $event"
    />
    <UiSkeletonList v-if="firstLoad" :rows="3" />
    <UiErrorState v-else-if="state === 'error'" compact @retry="load()" />
    <p v-else-if="!entries.length" class="text-v2-body-sm text-v2-muted" data-testid="role-history-empty">
      {{ person ? t("roles.history.emptyFiltered") : t("roles.history.empty") }}
    </p>
    <div v-else class="role-history-list" :class="{ 'is-refreshing': refreshing }" :aria-busy="refreshing">
      <TransitionGroup name="role-history" tag="ul" class="relative divide-y divide-v2-border rounded-v2-md border border-v2-border">
        <li v-for="entry in entries" :key="entry.id" class="flex items-baseline justify-between gap-v2-12 bg-v2-surface px-v2-12 py-v2-8 text-v2-body-sm" data-testid="role-history-row">
          <div class="min-w-0">
            <p class="text-v2-text">
              <span class="font-v2-strong">{{ who(entry) }}</span>
              <template v-if="entry.target_name"> → <span class="font-v2-strong">{{ entry.target_name }}</span></template>
            </p>
            <p class="text-v2-muted">{{ describe(entry) }}</p>
          </div>
          <time class="shrink-0 text-v2-caption text-v2-muted tabular-nums" :datetime="entry.created_at" :title="format.dateTime(entry.created_at)">{{ format.relative(entry.created_at) }}</time>
        </li>
      </TransitionGroup>
      <UiButton v-if="hasMore" variant="ghost" size="sm" class="mt-v2-8" :disabled="loadingMore" data-testid="role-history-more" @click="loadMore()">
        {{ t("roles.history.more") }}
      </UiButton>
    </div>
  </UiSection>
</template>

<style scoped>
/* Rows settle on the overshoot-free spring; transform and opacity only. */
:where(html.cam) .role-history-list { transition: opacity var(--dur-base) var(--ease-out); }
:where(html.cam) .role-history-list.is-refreshing { opacity: 0.55; }
:where(html.cam) .role-history-move { transition: transform var(--cam-dur-spring) var(--cam-ease-spring-firm); }
:where(html.cam) .role-history-enter-active { transition: opacity var(--dur-base) var(--ease-out), transform var(--cam-dur-spring) var(--cam-ease-spring-firm); }
:where(html.cam) .role-history-leave-active { transition: opacity var(--dur-fast) var(--ease-in); position: absolute; left: 0; right: 0; }
:where(html.cam) .role-history-enter-from { opacity: 0; transform: translateY(6px); }
:where(html.cam) .role-history-leave-to { opacity: 0; }
@media (prefers-reduced-motion: reduce) {
  :where(html.cam) .role-history-list,
  :where(html.cam) .role-history-move,
  :where(html.cam) .role-history-enter-active,
  :where(html.cam) .role-history-leave-active { transition: none; }
  :where(html.cam) .role-history-enter-from { transform: none; }
}
</style>
