<script setup lang="ts">
import { visibleQuickActions } from "~/utils/quickActions";

/** "Quick actions": the "+" sheet's actions this person may use, as buttons. */
const { t } = useI18n();
const { access } = usePageAccess();
const actions = computed(() => visibleQuickActions(access));
</script>

<template>
  <section v-if="actions.length" data-testid="home-quick" aria-labelledby="home-quick-title">
    <h2 id="home-quick-title" class="mb-v2-8 text-v2-title-sm font-v2-strong text-v2-strong">{{ t("home.quick.title") }}</h2>
    <ul class="flex flex-wrap gap-x-v2-8 gap-y-v2-4">
      <li v-for="action in actions" :key="action.key">
        <NuxtLink
          :to="action.to"
          class="flex min-h-10 items-center gap-2 rounded-v2-md px-3 py-2 text-start text-v2-body-sm font-medium text-v2-text transition-colors duration-150 hover:bg-v2-subtle hover:text-v2-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :data-testid="`home-quick-${action.key}`"
        >
          <component :is="action.icon" class="size-4 shrink-0 text-v2-brand-text" aria-hidden="true" />
          <span class="min-w-0">{{ t(action.labelKey) }}</span>
        </NuxtLink>
      </li>
    </ul>
  </section>
</template>
