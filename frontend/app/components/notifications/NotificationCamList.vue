<script setup lang="ts">
import { computed, ref, type VNodeRef } from "vue";
import type { AppNotification } from "~/types";
import NotificationItem from "~/components/notifications/NotificationItem.vue";
import NotificationRowActions from "~/components/notifications/NotificationRowActions.vue";
import { useCamFlip } from "~/composables/useCamFlip";
import { useNotificationRowActions } from "~/composables/useNotificationRowActions";
import { dayHeading, groupNotificationsByDay } from "~/utils/notifications";
import { todayIso } from "~/utils/date";

/**
 * The notifications flat on the sheet, one titled group per day (headings stay opaque when they stick: no glass on
 * content). A row opens the notification beside the list; the open one is marked current. The end of the list loads
 * older pages through the page's own observer (`sentinel`), with the button kept for keyboards. Under each row its
 * actions (`NotificationRowActions`): tick off the task, open the record by name, mark it read. A notification that is
 * deleted fades out where it stood and the rows and day titles under it close the gap; a new one lands (`useCamFlip`).
 */
const props = defineProps<{
  items: AppNotification[];
  currentId: string;
  hasMore: boolean;
  loadingMore: boolean;
  sentinel: VNodeRef;
}>();
const emit = defineEmits<{ open: [notification: AppNotification]; read: [notification: AppNotification]; more: [] }>();

const { t, locale } = useI18n();
const today = todayIso();
const groups = computed(() => groupNotificationsByDay(props.items));
const charity = useCharity();
const actions = useNotificationRowActions(() => charity.current.value?.id);
const root = ref<HTMLElement | null>(null);
useCamFlip(() => root.value, "li, h2");
</script>

<template>
  <div ref="root" class="space-y-v2-16" data-testid="notification-groups">
    <section v-for="group in groups" :key="group.day" :aria-labelledby="`day-${group.day}`">
      <h2 :id="`day-${group.day}`" class="sticky top-0 z-10 bg-v2-surface py-v2-8 text-v2-body-sm font-v2-strong text-v2-muted">
        {{ dayHeading(group.day, today, t, locale) }}
      </h2>
      <ul class="divide-y divide-v2-border">
        <li v-for="n in group.items" :key="n.id" :data-panel-current="n.id === currentId || undefined">
          <NotificationItem :notification="n" :current="n.id === currentId" @open="emit('open', $event)" />
          <NotificationRowActions :notification="n" :actions="actions" with-open class="pb-v2-12" @read="emit('read', $event)" />
        </li>
      </ul>
    </section>

    <div :ref="sentinel" aria-hidden="true" />
    <UiButton v-if="hasMore" variant="outline" class="w-full" :loading="loadingMore" data-testid="notifications-more" @click="emit('more')">
      {{ t("notifications.loadMore") }}
    </UiButton>
    <p v-else class="py-v2-8 text-center text-v2-body-sm text-v2-muted" data-testid="notifications-end">{{ t("notifications.end") }}</p>
  </div>
</template>
