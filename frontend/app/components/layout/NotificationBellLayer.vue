<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from "vue";
import { X } from "lucide-vue-next";
import type { AppNotification } from "~/types";
import NotificationItem from "~/components/notifications/NotificationItem.vue";
import NotificationRowActions from "~/components/notifications/NotificationRowActions.vue";
import { useNotificationRowActions } from "~/composables/useNotificationRowActions";

/**
 * The glass design's bell layer: a glass head (title, "Mark all read", close) over an opaque sheet — glass never on content. All / Unread, the latest rows with their actions
 * (tick off the task, mark read; the row itself opens the record), "All notifications" and the keys at the foot.
 * ↑/↓ move between rows, Esc closes (the bell takes the focus back). Phones open `/notifications` instead.
 */
const props = defineProps<{ items: AppNotification[]; listed: boolean; unread: number }>();
const emit = defineEmits<{ open: [notification: AppNotification]; read: [notification: AppNotification]; markAll: []; seeAll: []; close: [] }>();
const { t } = useI18n();
const charity = useCharity();
const actions = useNotificationRowActions(() => charity.current.value?.id);

const unreadOnly = ref(false);
const shown = computed(() => (unreadOnly.value ? props.items.filter((n) => !n.read_at) : props.items));
const list = ref<HTMLElement | null>(null);

function rows(): HTMLElement[] {
  return Array.from(list.value?.querySelectorAll<HTMLElement>("[data-testid=notification-item]") ?? []);
}
function move(e: KeyboardEvent) {
  const all = rows();
  const at = all.indexOf(document.activeElement as HTMLElement);
  if (at < 0 && !all.length) return;
  e.preventDefault();
  const next = all[Math.max(0, Math.min(all.length - 1, at + (e.key === "ArrowDown" ? 1 : -1)))];
  next?.focus();
}
onMounted(() => void nextTick(() => (rows()[0] ?? list.value?.closest<HTMLElement>("[role=dialog]")?.querySelector<HTMLElement>("[data-bell-close]"))?.focus({ preventScroll: true })));
</script>

<template>
  <div role="dialog" :aria-label="t('notifications.title')" class="cam-bell-layer" data-testid="notification-bell-layer" @keydown.up="move" @keydown.down="move">
    <UiGlass class="cam-bell-head flex items-center gap-v2-8 px-v2-16 py-v2-12">
      <p class="flex-1 text-v2-body font-v2-strong text-v2-strong">
        {{ t("notifications.title") }}
        <span v-if="unread" class="ms-v2-4 tabular-nums text-v2-muted">{{ unread }}</span>
      </p>
      <UiButton v-if="unread" variant="link" size="sm" data-testid="notification-bell-mark-all" @click="emit('markAll')">{{ t("notifications.markAllRead") }}</UiButton>
      <UiIconButton :label="t('notifications.cam.close')" variant="ghost" size="sm" data-bell-close @click="emit('close')"><X class="size-4" /></UiIconButton>
    </UiGlass>
    <div class="cam-bell-sheet">
      <div class="flex gap-v2-4 px-v2-16 pt-v2-12" role="group" :aria-label="t('notifications.cam.filter')">
        <button type="button" class="cam-chip" :aria-pressed="!unreadOnly" data-testid="notification-bell-all" @click="unreadOnly = false">{{ t("notifications.filterAll") }}</button>
        <button type="button" class="cam-chip" :aria-pressed="unreadOnly" data-testid="notification-bell-unread" @click="unreadOnly = true">
          {{ t("notifications.filterUnread") }} <span v-if="unread" class="tabular-nums">{{ unread }}</span>
        </button>
      </div>
      <div ref="list" class="custom-scrollbar max-h-[min(26rem,65vh)] overflow-y-auto py-v2-8">
        <div v-if="!listed" class="grid place-items-center px-v2-16 py-v2-32" data-testid="notification-bell-loading"><UiSpinner /></div>
        <p v-else-if="!shown.length" class="px-v2-16 py-v2-32 text-center text-v2-body-sm text-v2-muted" data-testid="notification-bell-empty">
          {{ unreadOnly ? t("notifications.noUnread") : t("notifications.empty") }}
        </p>
        <ul v-else class="divide-y divide-v2-border">
          <li v-for="n in shown" :key="n.id">
            <NotificationItem :notification="n" compact @open="emit('open', $event)" />
            <NotificationRowActions :notification="n" :actions="actions" compact class="pb-v2-8" @read="emit('read', $event)" />
          </li>
        </ul>
      </div>
      <footer class="flex items-center justify-between gap-v2-8 border-t border-v2-border px-v2-16 py-v2-8">
        <button type="button" class="text-v2-body-sm font-v2-strong text-v2-brand-text hover:underline" data-testid="notification-see-all" @click="emit('seeAll')">
          {{ t("notifications.seeAll") }}
        </button>
        <span class="hidden items-center gap-v2-4 text-v2-caption text-v2-muted sm:inline-flex" aria-hidden="true">
          <kbd class="rounded-v2-sm border border-v2-border px-v2-4">↑</kbd><kbd class="rounded-v2-sm border border-v2-border px-v2-4">↓</kbd> {{ t("notifications.cam.keysMove") }} · <kbd class="rounded-v2-sm border border-v2-border px-v2-4">Esc</kbd> {{ t("notifications.cam.keysClose") }}
        </span>
      </footer>
    </div>
  </div>
</template>
