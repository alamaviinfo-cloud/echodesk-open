<script setup lang="ts">
import { ArrowLeft } from "lucide-vue-next";
import AccountCamNav from "~/components/account/AccountCamNav.vue";
import AccountSharedDeviceCard from "~/components/account/AccountSharedDeviceCard.vue";
import { accountSections, type AccountSection } from "~/utils/accountSections";
import { useReturnLink } from "~/composables/useReturnLink";

definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const route = useRoute();
usePageTitle(computed(() => t("account.title")));
// Back to the page the person came from, else the home page.
const back = useReturnLink(() => ({ to: "/today", label: t("nav.home") }));

const device = useSharedDevice();
const sections = computed(() => accountSections(device.available.value));
const section = useRouteTab<AccountSection>("tab", "profile", sections);
const detail = computed(() => !!route.query.tab);
</script>

<template>
  <div class="mx-auto max-w-5xl md:grid md:grid-cols-[14rem_minmax(0,1fr)] md:gap-x-v2-32">
    <PageHeader :title="t('account.title')" :back-to="back?.to" :back-label="back?.label" class="md:col-span-2" />
    <AccountCamNav :sections="sections" :current="section" :detail="detail" />

    <div :class="['min-w-0', detail ? '' : 'max-md:hidden']" data-testid="account-cam-section">
      <NuxtLink to="/account" class="mb-v2-16 inline-flex items-center gap-v2-4 text-v2-body-sm font-v2-strong text-v2-brand-text md:hidden">
        <ArrowLeft class="size-4 rtl:-scale-x-100" aria-hidden="true" /> {{ t("account.cam.back") }}
      </NuxtLink>

      <div :id="`account-panel-${section}`" class="space-y-6">
        <template v-if="section === 'profile'">
          <AccountProfileCard />
          <AccountAppearanceCard />
          <AppInstallCard :dismissible="false" />
        </template>
        <template v-else-if="section === 'security'">
          <AccountPasswordCard />
          <AccountTwoFactorCard />
        </template>
        <AccountNotificationsCard v-else-if="section === 'notifications'" />
        <AccountSharedDeviceCard v-else />
      </div>
    </div>
  </div>
</template>
