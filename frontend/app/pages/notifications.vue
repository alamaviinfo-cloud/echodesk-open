<script setup lang="ts">
import { onBeforeUnmount } from "vue";
import { useNotificationFeed } from "~/composables/useNotificationFeed";
import { useFreshOnFocus } from "~/composables/useFreshOnFocus";
import { usePageRefresh } from "~/composables/usePageRefresh";
import NotificationsCamLayout from "~/components/notifications/NotificationsCamLayout.vue";

definePageMeta({ middleware: "auth" });

// Every notification, newest first and grouped by day; the bell opens this page on phones. The list keeps its place
// and the notification opens beside it (`NotificationsCamLayout`).
const { t } = useI18n();
const charity = useCharity();
usePageTitle(computed(() => t("notifications.title")));

const feed = useNotificationFeed();
const { unread } = feed;

watch(() => charity.current.value?.id, (id) => { if (id) void feed.load(); }, { immediate: true });
usePageRefresh(() => feed.load(true));
// A new notification (or one read on another device) shows up here without a reload.
useFreshOnFocus(() => feed.load(true));

// The page first says what the bell is for.
const countLine = computed(() => (unread.value ? t("notifications.unreadCount", { n: unread.value }, unread.value) : t("notifications.allRead")));
const description = computed(() => `${t("notifications.purpose")} ${countLine.value}`);
// Older pages load as the end of the list scrolls into view; the button stays for keyboards.
const sentinel = ref<HTMLElement | null>(null);
let observer: IntersectionObserver | null = null;
watch(sentinel, (el) => {
  observer?.disconnect();
  if (!el || typeof IntersectionObserver === "undefined") return;
  observer = new IntersectionObserver((entries) => {
    if (entries.some((entry) => entry.isIntersecting)) void feed.loadMore();
  }, { rootMargin: "200px" });
  observer.observe(el);
});
onBeforeUnmount(() => observer?.disconnect());
</script>

<template>
  <NotificationsCamLayout :feed="feed" :description="description" :sentinel="(el) => (sentinel = el as HTMLElement | null)" />
</template>
