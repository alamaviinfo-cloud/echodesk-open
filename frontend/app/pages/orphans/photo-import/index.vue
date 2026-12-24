<script setup lang="ts">
import { computed, ref } from "vue";
import { Camera, Lock, ShieldCheck } from "lucide-vue-next";
import type { TabItem } from "~/components/ui/Tabs.vue";
import type { PhotoImportDraftSummary, PhotoImportMode } from "~/types/photoImport";
import { usePhotoImportList } from "~/composables/usePhotoImportList";
import { usePageRefresh } from "~/composables/usePageRefresh";
import { DRAFT_STATUSES, MODES, PHOTO_IMPORT_ICON } from "~/utils/photoImport";
import PhotoImportNotice from "~/components/photoImport/PhotoImportNotice.vue";
import PhotoImportSwitch from "~/components/photoImport/PhotoImportSwitch.vue";
import PhotoImportLimits from "~/components/photoImport/PhotoImportLimits.vue";
import PhotoImportDraftList from "~/components/photoImport/PhotoImportDraftList.vue";
import PhotoImportAccessLog from "~/components/photoImport/PhotoImportAccessLog.vue";
import PhotoImportCamUpload from "~/components/photoImport/cam/PhotoImportCamUpload.vue";

// Photo import: a paper household form, a hand-kept list or a document photographed and read by Claude
// only; each draft waits for its uploader's review and approval. Opens for the import permissions (orphan files,
// household assessments) and for orphans.settings (the access log); the server decides every mode: "Upload photos" is the header's one primary and folds the upload
// open above the list, the switch and the limits share one line, a new draft's status echoes once.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const route = useRoute();
usePageTitle(computed(() => t("photoImport.title")));

const queryMode = typeof route.query.mode === "string" && (MODES as readonly string[]).includes(route.query.mode) ? (route.query.mode as PhotoImportMode) : null;
// The upload is folded open when the person came for it (`?mode=` from "Import from photos").
const uploadOpen = ref(!!queryMode);
const fresh = ref<string[]>([]);
const list = usePhotoImportList({ onSwitch: () => ([fresh.value, uploadOpen.value] = [[], false]) });
const { status, statusError, forbidden, drafts, draftsLoading, draftsError, statusFilter, load } = list;
usePageRefresh(load);

const TABS = ["drafts", "log"] as const;
const tabKeys = computed(() => TABS.filter((key) => key !== "log" || !!status.value?.can_view_log));
const tab = useRouteTab<(typeof TABS)[number]>("tab", "drafts", tabKeys);
const tabs = computed<TabItem[]>(() => [
  { key: "drafts", label: t("photoImport.tabs.drafts") },
  ...(status.value?.can_view_log ? [{ key: "log", label: t("photoImport.tabs.log") }] : []),
]);
const canUpload = computed(() => !!status.value?.enabled && !!status.value.ai.ready && MODES.some((mode) => status.value!.modes[mode]));
const statusOptions = computed(() => DRAFT_STATUSES.map((value) => ({ value, label: t(`photoImport.statuses.${value}`) })));

function uploaded(sent: PhotoImportDraftSummary[]) {
  [fresh.value, uploadOpen.value] = [sent.map((draft) => draft.id), false];
  list.afterUpload();
}
</script>

<template>
  <div>
    <PageHeader :title="t('photoImport.title')" :description="t('photoImport.subtitle')" :icon="PHOTO_IMPORT_ICON" back-to="/orphans/import" :back-label="t('orphans.import.title')">
      <template v-if="canUpload && tab === 'drafts'" #actions>
        <UiButton :aria-expanded="uploadOpen" aria-controls="photo-import-upload-area" data-testid="photo-import-cam-upload" @click="uploadOpen = !uploadOpen">
          <Camera class="size-4" aria-hidden="true" /> {{ t("photoImport.cam.upload") }}
        </UiButton>
      </template>
    </PageHeader>

    <EmptyState v-if="forbidden" :icon="Lock" :title="t('photoImport.noPermission')" data-testid="photo-import-no-permission" />
    <UiErrorState v-else-if="statusError && !status" :message="statusError" @retry="load" />
    <UiSkeletonList v-else-if="!status" :rows="4" />
    <div v-else class="space-y-v2-24">
      <p class="flex items-start gap-v2-8 text-v2-body-sm text-v2-muted" data-testid="photo-import-promise">
        <ShieldCheck class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("photoImport.promise", { days: status.limits.retention_days }) }}
      </p>
      <PhotoImportNotice :status="status" />
      <div class="flex flex-wrap items-center gap-x-v2-24 gap-y-v2-8" data-testid="photo-import-cam-line">
        <PhotoImportSwitch v-if="status.can_toggle" :status="status" inline @changed="status = $event" />
        <PhotoImportLimits v-if="status.enabled" :limits="status.limits" inline />
      </div>

      <UiTabs v-if="tabs.length > 1" v-model="tab" :tabs="tabs" id-prefix="photo-import" />
      <div :id="`photo-import-panel-${tab}`" role="tabpanel" :aria-labelledby="tabs.length > 1 ? `photo-import-tab-${tab}` : undefined" class="space-y-v2-24">
        <template v-if="tab === 'drafts'">
          <PhotoImportCamUpload v-if="canUpload" :open="uploadOpen" :status="status" :initial-mode="queryMode" @uploaded="uploaded" />
          <UiSection :title="t('photoImport.list.title')">
            <template #action>
              <UiSelect v-model="statusFilter" :options="statusOptions" :placeholder="t('photoImport.list.allStatuses')" size="sm" class="w-44" :aria-label="t('photoImport.list.status')" data-testid="photo-import-status-filter" />
            </template>
            <PhotoImportDraftList :drafts="drafts" :loading="draftsLoading" :error="draftsError" :filtered="!!statusFilter" :fresh="fresh" @retry="list.loadDrafts()" @clear-filters="statusFilter = ''" />
          </UiSection>
        </template>
        <PhotoImportAccessLog v-else-if="tab === 'log'" />
      </div>
    </div>
  </div>
</template>
