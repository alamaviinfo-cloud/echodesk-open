<script setup lang="ts">
import { onBeforeUnmount, onMounted, resolveComponent } from "vue";
import { isNavActive } from "~/utils/pageRegistry";
import { badgeText, isFocusScreen, mobileTabs, notificationTabBadge, taskTabBadge, type MobileTab, type TabBadge } from "~/utils/mobileTabs";
import { visibleQuickActions } from "~/utils/quickActions";
import { useMediaQuery } from "~/composables/useMediaQuery";
import { useMyTaskCounts } from "~/composables/useMyTaskCounts";
import { useNotificationUnread } from "~/composables/useNotificationFeed";
import { useSoftKeyboard } from "~/composables/useSoftKeyboard";
import { mediaBelow } from "~/utils/breakpoints";
import CamGlide from "~/components/ui/CamGlide.vue";

/** Bottom tab bar below `lg`. The tabs, badges and "+" float as one glass capsule over the sheet. */
const emit = defineEmits<{ "open-menu": [] }>();

const { t } = useI18n();
const route = useRoute();
const charity = useCharity();
const { access } = usePageAccess();
const quickOpen = ref(false);
const NuxtLink = resolveComponent("NuxtLink");

const quickActions = computed(() => visibleQuickActions(access));
const tabs = computed(() => mobileTabs(access, quickActions.value.length > 0));

// Out of the way while typing (like native apps) and on step-by-step field screens.
const keyboardOpen = useSoftKeyboard();
const focusScreen = computed(() => isFocusScreen(route.path));
const shown = computed(() => !keyboardOpen.value && !focusScreen.value);
// Toasts sit above the bar while it shows; on focus screens they move to the top, off the sticky button.
watch([shown, focusScreen], ([visible, focus]) => {
  if (typeof document === "undefined") return;
  document.documentElement.classList.toggle("has-tabbar", visible);
  document.documentElement.classList.toggle("toasts-top", focus);
}, { immediate: true });

function isActive(tab: MobileTab) {
  return !!tab.to && isNavActive(route.path, tab.to);
}

function onTap(tab: MobileTab) {
  if (tab.key === "quick") quickOpen.value = true;
  else if (tab.key === "menu") emit("open-menu");
}

// Badges: my task counts (asked again on route changes — at most once a minute — every
// 5 minutes and when the app comes back to the foreground) and the bell's unread count.
// The bar is only CSS-hidden on desktop, so nothing is fetched there.
const phone = useMediaQuery(mediaBelow("lg"));
const { counts, refresh: refreshCounts } = useMyTaskCounts();
const unread = useNotificationUnread();
const badges = computed<Partial<Record<MobileTab["key"], TabBadge | null>>>(() => ({
  tasks: taskTabBadge(counts.value),
  notifications: notificationTabBadge(unread.value),
}));
watch([phone, () => route.path, () => charity.current.value?.id], () => { if (phone.value) void refreshCounts(); }, { immediate: true });
const onVisible = () => { if (phone.value && document.visibilityState === "visible") void refreshCounts(); };
let timer: ReturnType<typeof setInterval> | null = null;

onMounted(() => {
  document.addEventListener("visibilitychange", onVisible);
  timer = setInterval(() => { if (phone.value) void refreshCounts(true); }, 5 * 60_000);
});
onBeforeUnmount(() => {
  document.documentElement.classList.remove("has-tabbar", "toasts-top");
  document.removeEventListener("visibilitychange", onVisible);
  if (timer) clearInterval(timer);
});
</script>

<template>
  <nav
    v-show="shown"
    class="cam-tabbar cam-glass"
    :aria-label="t('mobile.tabs.label')"
    data-testid="mobile-tab-bar"
  >
    <ul class="grid h-full items-center" :style="{ gridTemplateColumns: `repeat(${tabs.length}, minmax(0, 1fr))` }">
      <li v-for="tab in tabs" :key="tab.key" class="flex">
        <!-- The + sits in the capsule; its name is read, not shown. -->
        <button
          v-if="tab.key === 'quick'"
          type="button"
          class="cam-tab-quick flex flex-1 items-center justify-center"
          aria-haspopup="dialog"
          :aria-expanded="quickOpen"
          :data-testid="`tab-${tab.key}`"
          @click="onTap(tab)"
        >
          <span class="cam-tab-plus" aria-hidden="true"><component :is="tab.icon" class="size-6" /></span>
          <span class="sr-only">{{ t(tab.labelKey) }}</span>
        </button>
        <component
          :is="tab.to ? NuxtLink : 'button'"
          v-else
          :to="tab.to"
          :type="tab.to ? undefined : 'button'"
          class="cam-tab group"
          :aria-current="isActive(tab) ? 'page' : undefined"
          :data-testid="`tab-${tab.key}`"
          @click="onTap(tab)"
        >
          <CamGlide v-if="isActive(tab)" group="tabbar" class="cam-tab-pill" />
          <span class="relative grid h-7 w-12 place-items-center">
            <component :is="tab.icon" class="cam-tab-icon size-[22px]" :stroke-width="isActive(tab) ? 2.25 : 1.75" aria-hidden="true" />
            <span
              v-if="badges[tab.key]"
              :data-testid="`tab-badge-${tab.key}`"
              class="absolute -top-1 left-[calc(50%+4px)] grid h-[18px] min-w-[18px] place-items-center rounded-full px-1 text-[10px] font-bold tabular-nums ring-2 ring-card"
              :class="badges[tab.key]!.tone === 'danger' ? 'bg-rose-500 text-white' : 'bg-slate-600 text-white'"
              aria-hidden="true"
            >
              {{ badgeText(badges[tab.key]!.count) }}
            </span>
          </span>
          <span :class="isActive(tab) && 'font-semibold'">{{ t(tab.labelKey) }}</span>
          <span v-if="badges[tab.key]" class="sr-only">{{ t(badges[tab.key]!.labelKey, { n: badges[tab.key]!.count }, badges[tab.key]!.count) }}</span>
        </component>
      </li>
    </ul>
    <QuickAddSheet :open="quickOpen" :actions="quickActions" @close="quickOpen = false" />
  </nav>
</template>
