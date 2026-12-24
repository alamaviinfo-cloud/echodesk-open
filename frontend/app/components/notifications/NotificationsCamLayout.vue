<script setup lang="ts">
import { computed, type VNodeRef } from "vue";
import { BellOff, CheckCheck } from "lucide-vue-next";
import UiTabs from "~/components/ui/Tabs.vue";
import NotificationCamList from "~/components/notifications/NotificationCamList.vue";
import NotificationPanel from "~/components/notifications/NotificationPanel.vue";
import { useRecordPanel } from "~/composables/useRecordPanel";
import type { useNotificationFeed } from "~/composables/useNotificationFeed";

/**
 * `/notifications`: one primary action (mark all read), all / unread as a pill strip, the list flat on the sheet and
 * the notification beside it (`?item=`).
 */
const props = defineProps<{ feed: ReturnType<typeof useNotificationFeed>; description: string; sentinel: VNodeRef }>();

const { t } = useI18n();
const { items, hasMore, state, loadingMore, unreadOnly, unread } = props.feed;
const panel = useRecordPanel({ ids: () => items.value.map((n) => n.id) });

const filter = computed({ get: () => (unreadOnly.value ? "unread" : "all"), set: (key: string) => (unreadOnly.value = key === "unread") });
const tabs = computed(() => [
  { key: "all", label: t("notifications.filterAll") },
  { key: "unread", label: t("notifications.filterUnread") },
]);
</script>

<template>
  <div class="mx-auto max-w-3xl">
    <PageHeader :title="t('notifications.title')" :description="description">
      <template #actions>
        <UiButton v-if="unread" data-testid="notifications-mark-all" @click="feed.markAllRead()">
          <CheckCheck class="size-4" aria-hidden="true" /> {{ t("notifications.markAllRead") }}
        </UiButton>
      </template>
    </PageHeader>

    <UiTabs v-model="filter" :tabs="tabs" variant="pills" id-prefix="notifications" class="mb-v2-16" />

    <div :id="`notifications-panel-${filter}`" role="tabpanel" :aria-labelledby="`notifications-tab-${filter}`">
      <UiSkeletonList v-if="state === 'loading'" :rows="6" />
      <UiErrorState v-else-if="state === 'error'" :message="t('notifications.cam.loadError')" @retry="feed.load()" />
      <EmptyState
        v-else-if="!items.length && unreadOnly"
        variant="filtered"
        :icon="CheckCheck"
        :title="t('notifications.noUnread')"
        @clear="unreadOnly = false"
      />
      <EmptyState v-else-if="!items.length" :icon="BellOff" :title="t('notifications.cam.emptyTitle')" :description="t('notifications.empty')" />
      <NotificationCamList
        v-else
        :items="items"
        :current-id="panel.id.value"
        :has-more="hasMore"
        :loading-more="loadingMore"
        :sentinel="sentinel"
        @open="(n) => panel.open(n.id)"
        @read="(n) => feed.markRead(n)"
        @more="feed.loadMore()"
      />
    </div>

    <NotificationPanel :panel="panel" :feed="feed" />
  </div>
</template>
