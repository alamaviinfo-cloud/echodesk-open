<script setup lang="ts">
import { provide } from "vue";
import { SHELL_BACK_KEY } from "~/utils/pageBack";

const { t } = useI18n();
const route = useRoute();
const charity = useCharity();
const modules = useModules();
const navOpen = ref(false);
// The light field, the floating rail and tab bar, <main> as the opaque sheet.
const main = ref<HTMLElement | null>(null);

// Any navigation (including from inside the drawer) closes the mobile menu.
watch(() => route.fullPath, () => (navOpen.value = false));
// Switching charity (picker, invitation) loads that charity's modules.
watch(() => charity.current.value?.id, () => void modules.ensure(), { immediate: true });

// A paused organization shows why instead of pages that would only answer 403; the account page stays usable.
const locked = computed(() => modules.blocked.value && route.path !== "/account");

// Phones: the header shows the back arrow, so PageHeader hides its own back link.
provide(SHELL_BACK_KEY, true);

const twoFactor = useTwoFactorBanner();
onMounted(() => twoFactor.hydrate());

// Pull-to-refresh on <main>: the page's usePageRefresh handlers, or a remount of the page.
const { remountKey, run: refreshPage } = usePageRefreshState();
const { distance: pullDistance, pulling, refreshing } = usePullToRefresh(main, refreshPage);

</script>

<template>
  <ClientOnly>
    <div class="cam-field cam-field--rings relative flex h-dvh overflow-hidden text-foreground antialiased">
      <CamFieldRings />
      <a
        href="#main-content"
        class="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[200] focus:rounded-lg focus:bg-primary-600 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white"
      >{{ t("common.skipToContent") }}</a>

      <AppCamRail class="hidden lg:block" />

      <div class="cam-column cam-column--rail flex min-h-0 min-w-0 flex-1 flex-col">
        <AppHeader class="cam-header" :nav-open="navOpen" @open-nav="navOpen = true" />
        <AccountTwoFactorBanner v-if="twoFactor.visible.value" />
        <!-- `relative` keeps absolute descendants (sr-only labels) inside the scroller,
             otherwise they stretch <body> and the wheel scrolls the whole shell away;
             `isolate` keeps page z-indexes (sticky table cells) under the header menus. -->
        <main
          ref="main"
          id="main-content"
          tabindex="-1"
          class="cam-sheet custom-scrollbar relative isolate min-h-0 flex-1 overflow-y-auto overscroll-contain p-4 pb-8 outline-none md:p-6 md:pb-8 lg:p-8"
        >
          <PullToRefreshIndicator class="lg:hidden" :distance="pullDistance" :pulling="pulling" :refreshing="refreshing" />
          <PausedNotice v-if="locked" />
          <!-- Keyed so a pull-to-refresh without a page handler remounts the page. -->
          <div v-else :key="remountKey" class="contents"><OrphanSectionLock><slot /></OrphanSectionLock></div>
        </main>
        <!-- It floats as glass over the sheet (fixed), and the sheet pads for it. -->
        <MobileTabBar class="lg:hidden" @open-menu="navOpen = true" />
      </div>

      <MobileNavDrawer :open="navOpen" @close="navOpen = false" />

      <CommandPalette />
      <CamConnectionPill />
    </div>

    <FxConfetti />

    <!-- First paint mirrors the shell so the page doesn't flash a lone spinner. -->
    <template #fallback>
      <ShellBootSkeleton />
    </template>
  </ClientOnly>
</template>
