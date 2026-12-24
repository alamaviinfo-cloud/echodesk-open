<script setup lang="ts">
import { Bell } from "lucide-vue-next";
import type { AppNotification, NotificationsResponse } from "~/types";
import { useMediaQuery } from "~/composables/useMediaQuery";
import { useNotificationUnread } from "~/composables/useNotificationFeed";
import { notificationTarget } from "~/utils/notifications";
import NotificationBellLayer from "~/components/layout/NotificationBellLayer.vue";
import { mediaBelow } from "~/utils/breakpoints";

const POLL_MS = 60_000;
// The header bell: a layer of the latest notifications on wide screens (`NotificationBellLayer`); on
// phones (the app shell, below lg) it opens the full /notifications page.
const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const router = useRouter();
const phone = useMediaQuery(mediaBelow("lg"));

const open = ref(false);
const unread = useNotificationUnread();
const items = ref<AppNotification[]>([]);
// The list of this charity has arrived at least once (until then the dropdown shows a spinner, not "empty").
const listed = ref(false);
const wrapRef = ref<HTMLElement | null>(null);
const bellRef = ref<HTMLButtonElement | null>(null);
let pollTimer: ReturnType<typeof setInterval> | null = null;

const charityId = computed(() => charity.current.value?.id);

async function poll() {
  if (!charityId.value) return;
  try {
    const id = charityId.value;
    const data = await api.get<NotificationsResponse>(`/charities/${id}/notifications`);
    if (id !== charityId.value) return;
    unread.value = data.unread;
    items.value = data.results;
    listed.value = true;
  } catch {
    /* the bell is not critical: the next poll asks again */
  }
}

// On startup the charity's bootstrap request already brought the unread count: the list itself
// loads when the bell opens (or on the next minute's poll).
watch(charityId, (id) => {
  items.value = [];
  listed.value = false;
  if (id && !charity.isBootstrapped(id)) poll();
}, { immediate: true });

onMounted(() => {
  pollTimer = setInterval(poll, POLL_MS);
  document.addEventListener("click", onClickOutside);
});
onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer);
  document.removeEventListener("click", onClickOutside);
});

function onClickOutside(e: MouseEvent) {
  if (wrapRef.value && !wrapRef.value.contains(e.target as Node)) open.value = false;
}

function onBellClick() {
  if (phone.value) {
    open.value = false;
    router.push("/notifications");
    return;
  }
  open.value = !open.value;
  if (open.value) poll();
}

async function markAllRead() {
  if (!charityId.value) return;
  const data = await api.post<NotificationsResponse>(`/charities/${charityId.value}/notifications/mark-read`, { ids: null });
  unread.value = data.unread;
  items.value = data.results;
}

function openNotification(n: AppNotification) {
  open.value = false;
  if (!n.read_at && charityId.value) {
    api.post(`/charities/${charityId.value}/notifications/mark-read`, { ids: [n.id] }).then(poll);
  }
  const target = notificationTarget(n);
  if (target) router.push(target);
}

async function markOneRead(n: AppNotification) {
  if (n.read_at || !charityId.value) return;
  n.read_at = new Date().toISOString();
  unread.value = Math.max(0, unread.value - 1);
  try {
    const data = await api.post<NotificationsResponse>(`/charities/${charityId.value}/notifications/mark-read`, { ids: [n.id] });
    unread.value = data.unread;
  } catch {
    /* the row shows as read until the next poll */
  }
}

function closeLayer() {
  open.value = false;
  bellRef.value?.focus();
}

function seeAll() {
  open.value = false;
  router.push("/notifications");
}
</script>

<template>
  <div ref="wrapRef" class="relative" @keydown.esc.stop="closeLayer">
    <button
      ref="bellRef"
      type="button"
      data-testid="notification-bell"
      class="relative grid size-10 place-items-center rounded-full border border-border bg-card text-muted-foreground shadow-sm transition-colors duration-150 hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [@media(pointer:coarse)]:size-11"
      :aria-label="unread ? t('notifications.titleUnread', { n: unread }) : t('notifications.title')"
      :aria-haspopup="phone ? undefined : 'dialog'"
      :aria-expanded="phone ? undefined : open"
      @click="onBellClick"
    >
      <Bell class="size-4" />
      <span
        v-if="unread"
        class="absolute -right-0.5 -top-0.5 grid h-[18px] min-w-[18px] place-items-center rounded-full bg-rose-500 px-1 text-[11px] font-bold text-white ring-2 ring-card"
        aria-hidden="true"
      >
        {{ unread > 99 ? "99+" : unread }}
      </span>
    </button>

    <Transition
      enter-active-class="transition duration-150 ease-out"
      enter-from-class="opacity-0 -translate-y-1"
      leave-active-class="transition duration-100 ease-in"
      leave-to-class="opacity-0"
    >
      <NotificationBellLayer
        v-if="open"
        class="fixed inset-x-3 top-16 z-50 sm:absolute sm:inset-x-auto sm:end-0 sm:top-auto sm:mt-2 sm:w-[25rem]"
        :items="items"
        :listed="listed"
        :unread="unread"
        @open="openNotification"
        @read="markOneRead"
        @mark-all="markAllRead"
        @see-all="seeAll"
        @close="closeLayer"
      />
    </Transition>
  </div>
</template>
