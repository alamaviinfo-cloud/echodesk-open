<script setup lang="ts">
import LockedPage from "~/components/layout/LockedPage.vue";
import { MODULE_KEYS, moduleLabelKey } from "~/utils/modules";
import type { ModuleKey } from "~/types/modules";
import { findPageRule, findTitledPage } from "~/utils/pageRegistry";
import { permissionPlainName, roleDisplayName } from "~/utils/permissions";

definePageMeta({ middleware: "auth" });

const { t, te } = useI18n();
const route = useRoute();
const charity = useCharity();
const { canOpen } = usePageAccess();

/** The module that is off (`?module=`, set by the module guard), or null when a permission is missing (`?from=`). */
const offModule = computed(() => MODULE_KEYS.find((key: ModuleKey) => key === route.query.module) ?? null);
const from = computed(() => String(route.query.from ?? ""));
usePageTitle(computed(() => (offModule.value ? t("noAccess.moduleTitle") : t("noAccess.title"))));

const body = computed(() => {
  if (offModule.value) return t("noAccess.moduleBody", { module: t(moduleLabelKey(offModule.value)) });
  const page = findTitledPage(from.value);
  return page ? t("noAccess.bodyNamed", { page: t(page.labelKey) }) : t("noAccess.body");
});

/** The permission(s) the page needs, in plain words (any one is enough). */
const needed = computed(() => {
  const rule = offModule.value || !from.value ? null : findPageRule(from.value);
  const codes = rule?.anyPermission?.length ? rule.anyPermission : rule?.permission ? [rule.permission] : [];
  if (!codes.length) return "";
  return t("noAccess.needs", { permission: codes.map((code) => permissionPlainName(code, t, te)).join(` ${t("noAccess.or")} `) });
});
const role = computed(() =>
  offModule.value ? "" : (charity.permissions.value?.roles ?? []).map((name) => roleDisplayName(name, t)).join(", "),
);

const mayTurnOn = computed(() => !!offModule.value && charity.hasPermission("charity.edit") && canOpen("/settings"));
const who = computed(() => {
  if (!offModule.value) return t("noAccess.whoToAsk");
  return mayTurnOn.value ? "" : t("noAccess.moduleWho");
});
</script>

<template>
  <LockedPage :title="offModule ? t('noAccess.moduleTitle') : t('noAccess.title')" :body="body" :needed="needed" :role="role" :who="who">
    <template #actions>
      <UiButton v-if="mayTurnOn" data-testid="no-access-modules" @click="navigateTo('/settings?tab=modules')">{{ t("noAccess.openModules") }}</UiButton>
      <UiButton :variant="mayTurnOn ? 'outline' : undefined" data-testid="no-access-back" @click="navigateTo('/today')">{{ t("lockedPage.backHome") }}</UiButton>
    </template>
  </LockedPage>
</template>
