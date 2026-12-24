<script setup lang="ts">
/** The two views of the tasks pages: assigned to me (`/tasks/me`, where `/tasks` opens) and all lists (`/tasks`). */
defineProps<{ current: "mine" | "all" }>();
const { t } = useI18n();
const LINKS = [
  { key: "mine", to: "/tasks/me", label: "tasks.views.mine" },
  { key: "all", to: "/tasks", label: "tasks.views.allLists" },
] as const;
</script>

<template>
  <nav class="mb-v2-16 flex gap-v2-4 border-b border-v2-border" :aria-label="t('tasks.views.switchLabel')" data-testid="tasks-view-switch">
    <NuxtLink
      v-for="link in LINKS"
      :key="link.key"
      :to="link.to"
      class="-mb-px border-b-2 px-v2-12 py-v2-8 text-v2-body font-v2-strong transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      :class="current === link.key ? 'border-v2-brand text-v2-brand-text' : 'border-transparent text-v2-muted hover:text-v2-text'"
      :aria-current="current === link.key ? 'page' : undefined"
      :data-testid="`tasks-view-${link.key}`"
    >
      {{ t(link.label) }}
    </NuxtLink>
  </nav>
</template>
