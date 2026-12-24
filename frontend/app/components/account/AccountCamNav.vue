<script setup lang="ts">
import { Bell, ChevronRight, Lock, Smartphone, UserRound, type LucideIcon } from "lucide-vue-next";
import type { AccountSection } from "~/utils/accountSections";

/**
 * The list of account sections beside the open one (links, so Back on a phone returns to the list). Below `md` the list
 * is the page until a section is picked (`detail`), then the section is the page.
 */
defineProps<{ sections: AccountSection[]; current: AccountSection; detail: boolean }>();

const { t } = useI18n();
const ICONS: Record<AccountSection, LucideIcon> = { profile: UserRound, security: Lock, notifications: Bell, device: Smartphone };
</script>

<template>
  <nav :aria-label="t('account.cam.navLabel')" :class="detail ? 'max-md:hidden' : ''" data-testid="account-cam-nav">
    <ul class="space-y-v2-4">
      <li v-for="key in sections" :key="key">
        <NuxtLink
          :to="{ query: { tab: key } }"
          :aria-current="key === current ? 'page' : undefined"
          class="flex min-h-11 items-center gap-v2-12 rounded-v2-md px-v2-12 py-v2-8 text-v2-body text-v2-text hover:bg-v2-subtle focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring aria-[current=page]:bg-v2-brand-soft aria-[current=page]:font-v2-strong aria-[current=page]:text-v2-brand-text"
          :data-testid="`account-section-${key}`"
        >
          <component :is="ICONS[key]" class="size-4 shrink-0" aria-hidden="true" />
          <span class="min-w-0 flex-1">
            <span class="block">{{ t(`account.cam.sections.${key}.label`) }}</span>
            <span class="block text-v2-body-sm font-v2-regular text-v2-muted md:hidden">{{ t(`account.cam.sections.${key}.description`) }}</span>
          </span>
          <ChevronRight class="size-4 shrink-0 text-v2-muted md:hidden rtl:-scale-x-100" aria-hidden="true" />
        </NuxtLink>
      </li>
    </ul>
  </nav>
</template>
