<script setup lang="ts">
import {
  BarChart3, ClipboardList, FileUp, HandHeart, Home, MessageSquare, Package, Plus, Users,
} from "lucide-vue-next";
import type { TabItem } from "~/components/ui/Tabs.vue";
import PageHeader from "~/components/PageHeader.vue";
import UiActionBar from "~/components/ui/ActionBar.vue";
import UiButton from "~/components/ui/Button.vue";
import PeopleListPage from "~/components/people/PeopleListPage.vue";
import PeopleExportGroup from "~/components/people/PeopleExportGroup.vue";
import BeneficiaryHouseholdsPage from "~/components/beneficiaries/BeneficiaryHouseholdsPage.vue";
import BeneficiaryCamPanel from "~/components/beneficiaries/cam/BeneficiaryCamPanel.vue";
import type { PeopleExtraFilter } from "~/utils/peopleKinds";

definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const toast = useToast();
usePageTitle(computed(() => t("nav.beneficiaries")));
// One header above the tabs (title, subtitle and actions never change with the tab); the individuals tab is the people
// list template (components/people) without its own header, the households tab its sibling (BeneficiaryHouseholdsPage);
// distributions, feedback and reports keep their own panels.
// Bumped after an import so the template's list loads again.
const listVersion = ref(0);
const householdsPage = ref<{ reload: () => Promise<void> } | null>(null);
// The "Active / Archive" switch (a segmented control of its own, apart from the status chips) and (with view_sensitive)
// the vulnerability filter.
const templateFilters = computed<PeopleExtraFilter[]>(() => [
  {
    key: "scope", param: "archived", label: t("beneficiaries.scopeLabel"), type: "chips", fallback: "false", segment: true,
    options: SCOPES.map((s) => ({ value: s, label: t(`beneficiaries.${s}`), apiValue: s === "archived" ? "true" : "false" })),
  },
  ...(canSeeSensitive.value
    ? [{ key: "vuln", param: "vulnerability", label: t("beneficiaries.vulnerability"), type: "select" as const, placeholder: t("beneficiaries.allVulns"), options: vulnOptions.value }]
    : []),
]);

const TAB_KEYS = ["individuals", "households", "distributions", "feedback", "reports"] as const;
type Tab = (typeof TAB_KEYS)[number];
const VULNS = ["orphan", "widow", "disabled", "elderly", "chronic", "single_parent", "unaccompanied_minor"];
const SCOPES = ["active", "archived"] as const;

// The tab lives in the URL so a refresh, a shared link or "Back" keeps it.
const tab = useRouteTab<Tab>("tab", "individuals", TAB_KEYS);


const showImport = ref(false);

const charityId = computed(() => charity.current.value?.id);
const canView = computed(() => charity.hasPermission("beneficiaries.view"));
const canCreate = computed(() => charity.hasPermission("beneficiaries.create"));
// Exports carry ID numbers and phones, so they need their own permission (viewing isn't enough).
const canExport = computed(() => charity.hasPermission("beneficiaries.export"));
// Filtering by a field the role can't see would reveal it anyway.
const canSeeSensitive = computed(() => charity.hasPermission("beneficiaries.view_sensitive"));
const canImport = computed(() => charity.hasPermission("beneficiaries.import") || charity.hasPermission("beneficiaries.create"));

const tabs = computed<TabItem[]>(() => [
  { key: "individuals", label: t("beneficiaries.tabIndividuals"), icon: Users },
  { key: "households", label: t("beneficiaries.tabHouseholds"), icon: Home },
  { key: "distributions", label: t("beneficiaries.distributions"), icon: Package },
  { key: "feedback", label: t("beneficiaries.feedback"), icon: MessageSquare },
  { key: "reports", label: t("beneficiaries.reports"), icon: BarChart3 },
]);
// One filled primary, chosen by the tab (Haneler adds a household, every other tab a beneficiary); the rest in "⋯".
const primaryAction = computed(() => (tab.value === "households" ? "household" : "add"));
const vulnOptions = computed(() => VULNS.map((v) => ({ value: v, label: t(`beneficiaries.vuln_${v}`) })));

// Tenant: a switch closes every form in the same tick. The forms are keyed by the charity too, so a save that
// answers after a switch never opens the old record here.
watch(charityId, (id, before) => {
  if (!before || id === before) return;
  showImport.value = false;
}, { flush: "sync" });

// A new person or household is a full page with its index and a draft; a household is changed on its
// record page.
const addIndividual = () => navigateTo("/beneficiaries/new");
const addHousehold = () => navigateTo("/beneficiaries/new?kind=household");

function onImported() {
  showImport.value = false;
  if (tab.value === "individuals") listVersion.value++;
  else void householdsPage.value?.reload();
}

const EXPORT_FORMATS = ["xlsx", "csv"] as const;
async function exportFile(format: "csv" | "xlsx") {
  if (!charityId.value) return;
  try {
    await api.download(`/charities/${charityId.value}/beneficiaries/export.${format}`);
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}
</script>

<template>
  <div>
    <PageHeader :title="t('people.kinds.beneficiary.title')" :description="t('people.kinds.beneficiary.subtitle')" :icon="HandHeart">
      <template #actions>
        <UiActionBar :primary="primaryAction" :wide-keep="1">
          <UiButton v-if="canCreate" key="add" data-testid="beneficiaries-add" @click="addIndividual()">
            <Plus class="size-4" aria-hidden="true" /> {{ t("people.kinds.beneficiary.add") }}
          </UiButton>
          <UiButton v-if="canCreate" key="household" data-testid="beneficiaries-add-household" @click="addHousehold()">
            <Plus class="size-4" aria-hidden="true" /> {{ t("beneficiaries.addHousehold") }}
          </UiButton>
          <UiButton v-if="canView" key="applications" variant="outline" data-testid="beneficiaries-applications" @click="navigateTo('/forms?kind=beneficiary')">
            <ClipboardList class="size-4" aria-hidden="true" /> {{ t("applications.listLink.beneficiary") }}
          </UiButton>
          <UiButton v-if="canImport" key="import" variant="outline" data-testid="beneficiaries-import" @click="showImport = true">
            <FileUp class="size-4" aria-hidden="true" /> {{ t("people.import") }}
          </UiButton>
          <PeopleExportGroup key="export" :formats="canExport ? EXPORT_FORMATS : []" testid-prefix="beneficiaries-export" @pick="exportFile" />
        </UiActionBar>
      </template>
    </PageHeader>

    <UiTabs v-model="tab" :tabs="tabs" id-prefix="beneficiaries" class="mb-v2-16" />

    <div :id="`beneficiaries-panel-${tab}`" role="tabpanel" :aria-labelledby="`beneficiaries-tab-${tab}`">
      <PeopleListPage
        v-if="tab === 'individuals'"
        :key="listVersion"
        kind="beneficiary"
        :charity-id="charityId"
        :extra-filters="templateFilters"
        record-panel
        hide-header
        @add="addIndividual()"
        @import="showImport = true"
      >
        <template #panel="{ panel }">
          <BeneficiaryCamPanel :panel="panel" />
        </template>
      </PeopleListPage>
      <BeneficiaryHouseholdsPage
        v-else-if="tab === 'households'"
        ref="householdsPage"
        :charity-id="charityId"
        @add-household="addHousehold()"
      />
      <BeneficiaryDistributions v-else-if="tab === 'distributions' && charityId" :key="`dist-${charityId}`" :charity-id="charityId" :can-edit="canCreate" />
      <BeneficiaryFeedback v-else-if="tab === 'feedback' && charityId" :key="`feedback-${charityId}`" :charity-id="charityId" :can-edit="canCreate" />
      <BeneficiaryReports v-else-if="tab === 'reports' && charityId" :key="`reports-${charityId}`" :charity-id="charityId" />
    </div>
    <BeneficiaryImportModal
      v-if="charityId"
      :key="`import-${charityId}`"
      :open="showImport"
      :charity-id="charityId"
      @close="showImport = false"
      @imported="onImported"
    />
  </div>
</template>
