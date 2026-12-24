<script setup lang="ts">
import { computed, watch } from "vue";
import { ArrowRight } from "lucide-vue-next";
import UiDrawer from "~/components/ui/Drawer.vue";
import { usePanelRecord } from "~/composables/usePanelRecord";
import type { RecordPanel } from "~/composables/useRecordPanel";
import type { useNotificationFeed } from "~/composables/useNotificationFeed";
import type { AppNotification } from "~/types";
import {
  notificationAction, notificationActor, notificationIcon, notificationSubject, notificationTarget,
} from "~/utils/notifications";

/**
 * One notification beside the list (`?item=<id>`, up and down through the rows loaded). There is no
 * single-notification endpoint, so the panel shows only a row of the list read in its own organization. Showing it
 * marks it read; the link goes where the bell's row goes.
 */
const props = defineProps<{ panel: RecordPanel; feed: ReturnType<typeof useNotificationFeed> }>();

const { t, locale } = useI18n();
const charity = useCharity();
const fmt = useFormat();

const find = (id: string) => props.feed.items.value.find((n) => n.id === id) ?? null;
const open = usePanelRecord<AppNotification>(props.panel, {
  // Only a list that belongs to the organization now open; a switch waits for the new list.
  enabled: () => props.feed.state.value === "ready" && props.feed.loadedFor.value === (charity.current.value?.id ?? ""),
  listed: find,
  load: async (id) => {
    const found = find(id);
    if (!found) throw new Error("notifications.cam.gone");
    return found;
  },
});
const n = computed(() => open.record.value);
watch(n, (shown) => {
  if (shown) void props.feed.markRead(shown);
});
const target = computed(() => (n.value ? notificationTarget(n.value) : null));
</script>

<template>
  <UiDrawer :open="panel.isOpen.value" :title="n ? notificationSubject(n, t, locale) : t('notifications.title')" width-class="sm:w-[480px]" :panel="panel" @close="panel.close()">
    <div class="custom-scrollbar flex-1 overflow-y-auto overscroll-contain px-v2-24 py-v2-16" data-testid="notification-panel">
      <UiErrorState v-if="open.state.value === 'error'" compact :message="t('notifications.cam.gone')" @retry="open.reload()" />
      <div v-else-if="n" class="space-y-v2-12">
        <div class="flex items-start gap-v2-12">
          <span class="grid size-10 shrink-0 place-items-center rounded-v2-md bg-v2-brand-soft text-v2-brand-text" aria-hidden="true">
            <component :is="notificationIcon(n)" class="size-[18px]" />
          </span>
          <p class="min-w-0 flex-1 text-v2-body text-v2-text">
            <strong v-if="notificationActor(n, t)" class="font-v2-strong text-v2-strong">{{ notificationActor(n, t) }}</strong>
            {{ notificationAction(n, t) }}
          </p>
        </div>
        <p class="whitespace-pre-wrap break-words text-v2-title-sm font-v2-strong text-v2-strong" data-testid="notification-panel-subject">{{ notificationSubject(n, t, locale) }}</p>
        <p class="text-v2-body-sm text-v2-muted"><time :datetime="n.created_at">{{ fmt.dateTime(n.created_at) }}</time></p>
        <NuxtLink
          v-if="target"
          :to="target"
          class="inline-flex items-center gap-v2-4 text-v2-body-sm font-v2-strong text-v2-brand-text hover:underline"
          data-testid="notification-panel-open"
        >
          {{ t("notifications.cam.open") }} <ArrowRight class="size-4 rtl:-scale-x-100" aria-hidden="true" />
        </NuxtLink>
        <p v-else class="text-v2-body-sm text-v2-muted">{{ t("notifications.cam.noTarget") }}</p>
      </div>
      <UiSkeletonList v-else variant="list" :rows="3" />
    </div>
  </UiDrawer>
</template>
