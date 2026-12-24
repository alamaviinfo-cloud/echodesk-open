<script setup lang="ts">
import { computed, nextTick, watch } from "vue";
import { Eye, Settings } from "lucide-vue-next";
import { settingsLabelKey, settingsSectionOfTab, settingsSectionVisible } from "~/utils/settingsDirectory";
import SettingsCamNav from "~/components/settings/SettingsCamNav.vue";
import SettingsCamLede from "~/components/settings/SettingsCamLede.vue";
import SettingsSections from "~/components/settings/SettingsSections.vue";
import SettingsCamClosedNote from "~/components/settings/SettingsCamClosedNote.vue";
import { mediaBelow } from "~/utils/breakpoints";
import { useMediaQuery } from "~/composables/useMediaQuery";

definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const charity = useCharity();
const route = useRoute();
usePageTitle(computed(() => t("nav.settings")));

const charityId = computed(() => charity.current.value?.id ?? "");
const { access } = usePageAccess();
// Without charity.edit the organization's sections are shown read-only, and editing tools are hidden.
const canEdit = computed(() => charity.hasPermission("charity.edit"));
const EDIT_TABS = ["general", "profile", "modules"];

// Settings is a directory; a section opens by its address (`?tab=`).
const queryTab = computed(() => (typeof route?.query?.tab === "string" ? route.query.tab : ""));
const wanted = computed(() => (queryTab.value ? settingsSectionOfTab(queryTab.value) : null));
// A section the person may not open shows the list. Permissions arrive later than the page, so this follows them: a
// section that becomes allowed once they load opens then.
const openSection = computed(() => (wanted.value && settingsSectionVisible(wanted.value, access) ? wanted.value : null));
const refusedSection = computed(() => (openSection.value ? null : wanted.value));
const shown = computed(() => (openSection.value ? queryTab.value : ""));
const inDirectory = computed(() => !openSection.value);

// Below `md` the open section is drawn in place under its row (the list stays), so the header keeps the organization's
// name there instead of naming the section again.
const phone = useMediaQuery(mediaBelow("md"));
const inlineTarget = computed(() => (phone.value && openSection.value ? `#settings-cam-inline-${openSection.value.id}` : ""));
// The row the section opened under comes to the top, so the section is what the person sees.
watch(inlineTarget, (target) => {
  if (!target) return;
  void nextTick(() => {
    const row = document.querySelector(`[data-testid=settings-cam-row-${openSection.value?.id}]`);
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    row?.scrollIntoView?.({ block: "start", behavior: reduce ? "auto" : "smooth" });
  });
});
const headerDescription = computed(() =>
  openSection.value && !phone.value ? t(settingsLabelKey(openSection.value.id)) : charity.current.value?.name,
);
</script>

<template>
  <div class="md:grid md:grid-cols-[15rem_minmax(0,1fr)] md:gap-x-v2-32 lg:grid-cols-[17rem_minmax(0,1fr)]">
    <PageHeader :title="t('nav.settings')" :description="headerDescription" :icon="Settings" class="md:col-span-2" />
    <SettingsCamNav :current="openSection?.id" :detail="!inDirectory" />

    <div class="min-w-0" data-testid="settings-cam-content">
    <SettingsCamClosedNote v-if="inDirectory && refusedSection" :section="refusedSection" />
    <SettingsCamLede v-if="inDirectory" />

    <Teleport v-else defer :to="inlineTarget || 'body'" :disabled="!inlineTarget">
    <div class="settings-cam-section min-w-0" data-testid="settings-cam-section">
      <p
        v-if="!canEdit && EDIT_TABS.includes(shown)"
        class="mb-5 flex items-start gap-2 rounded-xl border border-border bg-muted/50 px-4 py-3 text-sm text-slate-700"
        role="note"
        data-testid="settings-readonly"
      >
        <Eye class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("settings.readOnly") }}
      </p>

      <SettingsSections
        v-if="charityId"
        :charity-id="charityId"
        :shown="shown"
        :can-edit="canEdit"
      />
    </div>
    </Teleport>
    </div>
  </div>
</template>
