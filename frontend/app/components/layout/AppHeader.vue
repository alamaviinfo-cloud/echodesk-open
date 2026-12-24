<script setup lang="ts">
import type { UiLocale } from "~/utils/uiLocales";
import { Check, ChevronDown, ChevronRight, Globe, LifeBuoy, LogOut, Repeat, Search, UserRound } from "lucide-vue-next";
import { cn } from "~/utils/cn";
import { findTitledPage } from "~/utils/pageRegistry";
import { menuCrumb } from "~/utils/menu";
import { settingsCrumb } from "~/utils/settingsDirectory";
import { isClient } from "~/utils/env";
import { useHelpUrl } from "~/composables/useHelpUrl";
import { PAGE_TRAIL_STATE, type PageCrumb } from "~/composables/usePageTrail";

defineProps<{ class?: string; navOpen?: boolean }>();
const emit = defineEmits<{ "open-nav": [] }>();

const { t, locale, locales } = useI18n();
// The avatar menu's language is saved on the account.
const accountLocale = useAccountLocale();
// The router's route, not `useRoute()`, which follows the rendered page: the lock screen of the child files renders none.
const route = useRouter().currentRoute;
const charity = useCharity();
const myCharities = useMyCharities();
const severalCharities = myCharities.several;
const signOut = useSignOut();
const palette = useCommandPalette();
const { user, initials, ensure } = useCurrentUser();
const help = useHelpUrl();
const accountLabel = computed(() => t("account.menu"));
const openHelp = () => navigateTo(help.url(), { external: true, open: { target: "_blank" } });
const pageTitle = useState<string>("page:title", () => "");
// A page nested under a record names the levels in between (`usePageTrail`).
const pageTrail = useState<PageCrumb[]>(PAGE_TRAIL_STATE, () => []);

onMounted(() => {
  void ensure();
  void myCharities.ensure();
});

// The breadcrumb reads the page registry: a page outside the menu keeps its name.
const page = computed(() => findTitledPage(route.value.path));
// The trail names the menu's area and entry; a page outside it gets no area.
// A settings section, or a page only Settings leads to, reads "Settings › Section".
const crumb = computed(() => {
  const tab = typeof route.value.query?.tab === "string" ? route.value.query.tab : null;
  return menuCrumb(route.value.path) ?? settingsCrumb(route.value.path, tab);
});
const pageLabel = computed(() => (page.value ? t(page.value.labelKey) : ""));
const itemLabel = computed(() => (crumb.value ? t(crumb.value.labelKey) : pageLabel.value));
// An area named like its page ("Tasks › Tasks") adds nothing to the trail.
const groupLabel = computed(() => {
  const key = crumb.value?.areaLabelKey;
  if (!key) return "";
  const label = t(key);
  return label === itemLabel.value ? "" : label;
});
const sectionTo = computed(() => crumb.value?.to ?? page.value?.to ?? "");
// Detail pages set a record title (e.g. a person's name) that differs from the section.
// A record shown at its list's address (`usePageRecord`) counts as a detail too.
const pageRecords = useState<number>("page:record", () => 0);
const isDetail = computed(() => !!sectionTo.value && (route.value.path !== sectionTo.value.split("?")[0] || pageRecords.value > 0));
const currentLabel = computed(() => (isDetail.value ? pageTitle.value || pageLabel.value || itemLabel.value : itemLabel.value || pageTitle.value));
// The trail never says the same words twice: the large title brings the last crumb into view once the page header
// has scrolled away.

useHead({ title: currentLabel });

const localeOptions = computed(() => locales.value as Array<{ code: UiLocale; name?: string }>);
const shortcut = isClient && /Mac|iPhone|iPad/.test(navigator.platform) ? "⌘K" : "Ctrl K";
</script>

<template>
  <!-- Phones and tablets (below lg) get an app bar: back/mark, title, bell, avatar;
       search and language live in the menu drawer there. -->
  <header :class="cn('relative z-20 box-content flex h-14 shrink-0 items-center gap-2 border-b border-border bg-card/90 px-3 pt-safe backdrop-blur-sm sm:gap-3 md:px-6 lg:box-border lg:h-16 lg:pt-0', $props.class)">
    <AppHeaderLead class="lg:hidden" :nav-open="navOpen" @open-nav="emit('open-nav')" />

    <nav :aria-label="t('common.breadcrumb')" class="min-w-0 flex-1">
      <ol class="cam-crumbs flex min-w-0 items-center gap-1.5 text-base lg:text-sm">
        <template v-if="groupLabel">
          <li class="hidden shrink-0 text-muted-foreground lg:block">{{ groupLabel }}</li>
          <li class="hidden shrink-0 text-muted-foreground lg:block" aria-hidden="true"><ChevronRight class="size-4" /></li>
        </template>
        <template v-if="isDetail && itemLabel !== currentLabel">
          <li class="hidden shrink-0 lg:block">
            <NuxtLink :to="sectionTo" class="text-muted-foreground transition-colors hover:text-foreground">{{ itemLabel }}</NuxtLink>
          </li>
          <li class="hidden shrink-0 text-muted-foreground lg:block" aria-hidden="true"><ChevronRight class="size-4" /></li>
        </template>
        <template v-for="(step, index) in isDetail ? pageTrail : []" :key="`trail-${index}`">
          <li class="hidden min-w-0 truncate lg:block" data-testid="header-trail-step">
            <NuxtLink v-if="step.to" :to="step.to" class="text-muted-foreground transition-colors hover:text-foreground">{{ step.label }}</NuxtLink>
            <span v-else class="text-muted-foreground">{{ step.label }}</span>
          </li>
          <li class="hidden shrink-0 text-muted-foreground lg:block" aria-hidden="true"><ChevronRight class="size-4" /></li>
        </template>
        <li class="min-w-0 truncate font-semibold text-foreground" aria-current="page">{{ currentLabel }}</li>
      </ol>
    </nav>

    <button
      type="button"
      class="hidden h-10 items-center gap-2 rounded-full border border-border bg-card px-3.5 text-sm text-muted-foreground shadow-sm transition-colors duration-150 hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring lg:inline-flex"
      @click="palette.show()"
    >
      <Search class="size-4" />
      <span>{{ t("commandPalette.trigger") }}</span>
      <kbd class="rounded border border-border bg-muted/60 px-1.5 text-[11px] font-medium">{{ shortcut }}</kbd>
    </button>

    <!-- Phones get the search entry in the app bar too. -->
    <UiIconButton class="lg:hidden" :label="t('commandPalette.trigger')" aria-haspopup="dialog" data-testid="cam-palette-trigger" @click="palette.show()">
      <Search class="size-5" aria-hidden="true" />
    </UiIconButton>

    <AppOrgZoneChip />
    <NotificationBell />

    <UiDropdown width-class="w-64" max-height-class="max-h-[min(85vh,36rem)]" data-testid="account-menu">
      <template #trigger="{ toggle, attrs }">
        <button
          type="button"
          v-bind="attrs"
          class="flex h-10 items-center gap-1.5 rounded-full border border-border bg-card pl-1 pr-2 shadow-sm transition-colors duration-150 hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring max-lg:px-1 [@media(pointer:coarse)]:h-11"
          :aria-label="initials ? `${initials} · ${accountLabel}` : accountLabel"
          @click="toggle"
        >
          <span class="relative grid size-8 place-items-center rounded-full bg-primary-600 text-xs font-bold text-white">
            <span aria-hidden="true">{{ initials || "·" }}</span>
          </span>
          <ChevronDown class="hidden size-3.5 text-muted-foreground lg:block" />
        </button>
      </template>
      <div class="mb-1 border-b border-border px-3 pb-2.5 pt-1.5">
        <p class="truncate text-sm font-semibold text-foreground">{{ user?.full_name || "—" }}</p>
        <p v-if="user && user.full_name !== user.email" class="truncate text-xs text-muted-foreground">{{ user.email }}</p>
        <p v-if="charity.current.value" class="mt-1.5 truncate text-xs text-muted-foreground">
          <span class="text-muted-foreground">{{ t("charity.active") }}:</span> {{ charity.current.value.name }}
        </p>
      </div>
      <UiDropdownItem :icon="UserRound" @select="navigateTo('/account')">{{ t("account.title") }}</UiDropdownItem>
      <UiDropdownItem v-if="severalCharities" :icon="Repeat" data-testid="switch-charity" @select="navigateTo('/auth/select-charity')">{{ t("charity.switch") }}</UiDropdownItem>
      <UiDropdownItem v-if="help.enabled" :icon="LifeBuoy" @select="openHelp">{{ t("nav.help") }}</UiDropdownItem>
      <AppearanceMenu />
      <div class="my-1 hidden border-t border-border lg:block" />
      <p class="hidden items-center gap-2 px-3 pb-1 pt-1.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground lg:flex">
        <Globe class="size-3.5" aria-hidden="true" />{{ t("common.language") }}
      </p>
      <UiDropdownItem
        v-for="loc in localeOptions"
        :key="loc.code"
        :active="locale === loc.code"
        :checked="locale === loc.code"
        class="hidden lg:flex"
        @select="accountLocale.choose(loc.code)"
      >
        <span class="flex-1">{{ loc.name || loc.code }}</span>
        <Check v-if="locale === loc.code" class="size-4" />
      </UiDropdownItem>
      <div class="my-1 border-t border-border" />
      <UiDropdownItem :icon="LogOut" danger @select="signOut">{{ t("auth.logout") }}</UiDropdownItem>
    </UiDropdown>
  </header>
</template>
