<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { FileSpreadsheet } from "lucide-vue-next";
import { useOrphanImport } from "~/composables/useOrphanImport";
import OrphanImportBatches from "~/components/orphans/OrphanImportBatches.vue";
import PhotoImportEntry from "~/components/photoImport/PhotoImportEntry.vue";
import OrphanCamNoAccess from "~/components/orphans/cam/OrphanCamNoAccess.vue";
import OrphanImportCamWizard from "~/components/orphans/cam/OrphanImportCamWizard.vue";

// Import from a table: a four-step wizard (`OrphanImportCamWizard`) and
// the earlier imports with their undo. Needs the programme, edit and import permissions (backend import_routes.py).
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const charity = useCharity();
usePageTitle(computed(() => t("orphans.import.title")));

const can = (permission: string) => charity.hasPermission(permission);
const allowed = computed(() => can("orphans.program") && can("orphans.edit") && can("orphans.import"));
const charityId = computed(() => charity.current.value?.id ?? "");
const flow = useOrphanImport();
const batchesVersion = ref(0);

// Another organization: the file belongs to the one it was picked for. Dropped in the switch's own tick, so a dry run
// or import answering after it is thrown away (`useOrphanImport`) and nothing of it shows in the new organization.
watch(charityId, () => flow.drop(), { flush: "sync" });
</script>

<template>
  <div>
    <PageHeader :title="t('orphans.import.title')" :description="t('orphans.import.subtitle')" :icon="FileSpreadsheet" back-to="/orphans" :back-label="t('orphans.title')">
      <template #actions>
        <UiButton variant="outline" size="sm" data-testid="photo-attach-link" @click="navigateTo('/orphans/photo-attach')">{{ t("orphans.photoAttach.title") }}</UiButton>
        <PhotoImportEntry mode="list" />
      </template>
    </PageHeader>
    <OrphanCamNoAccess v-if="!allowed" :reason="t('orphans.import.noPermission')" back-to="/orphans" :back-label="t('orphans.title')" data-testid="import-no-permission" />
    <div v-else class="space-y-v2-24">
      <OrphanImportCamWizard :key="charityId" :flow="flow" :identity="can('orphans.identity')" @committed="batchesVersion += 1" />
      <UiSection :title="t('orphans.import.batches.title')" :description="t('orphans.import.batches.description')">
        <OrphanImportBatches :charity-id="charityId" :version="batchesVersion" />
      </UiSection>
    </div>
  </div>
</template>
