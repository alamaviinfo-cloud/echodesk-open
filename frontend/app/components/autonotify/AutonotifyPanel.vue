<script setup lang="ts">
import type { TabItem } from "~/components/ui/Tabs.vue";

/**
 * Settings → automatic e-mails (`autonotify.view`): the rules every module brings, the organization's sending
 * settings and the send log. Changing anything needs `autonotify.manage`.
 */
defineProps<{ charityId: string }>();

const { t } = useI18n();
const charity = useCharity();
const canManage = computed(() => charity.hasPermission("autonotify.manage"));
const sections = computed<TabItem[]>(() => [
  { key: "rules", label: t("autonotify.ui.sections.rules") },
  { key: "settings", label: t("autonotify.ui.sections.settings") },
  { key: "log", label: t("autonotify.ui.sections.log") },
]);
const section = useRouteTab<string>("sub", "rules", computed(() => sections.value.map((item) => item.key)));
</script>

<template>
  <div class="space-y-v2-16" data-testid="autonotify-panel">
    <p class="text-v2-body-sm text-v2-muted">{{ t("autonotify.ui.intro") }}</p>
    <UiTabs v-model="section" :tabs="sections" variant="pills" id-prefix="autonotify" />
    <div :id="`autonotify-panel-${section}`" role="tabpanel" :aria-labelledby="`autonotify-tab-${section}`">
      <AutonotifyRuleList v-if="section === 'rules'" :charity-id="charityId" :can-manage="canManage" />
      <AutonotifySettingsCard v-else-if="section === 'settings'" :charity-id="charityId" :can-manage="canManage" />
      <AutonotifySendLog v-else :charity-id="charityId" />
    </div>
  </div>
</template>
