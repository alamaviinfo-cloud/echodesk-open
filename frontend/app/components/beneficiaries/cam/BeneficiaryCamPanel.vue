<script setup lang="ts">
import { computed } from "vue";
import UiDrawer from "~/components/ui/Drawer.vue";
import BeneficiaryCamPanelBody from "~/components/beneficiaries/cam/BeneficiaryCamPanelBody.vue";
import { usePanelRecord } from "~/composables/usePanelRecord";
import type { RecordPanel } from "~/composables/useRecordPanel";
import type { Beneficiary } from "~/types";

/**
 * A beneficiary open beside the list (`/beneficiaries?item=<id>`, ↑/↓ through the loaded rows, a bottom sheet on
 * phones). Every open reads `GET …/beneficiaries/{id}` fresh (no `listed`): which
 * fields are withheld (`sensitive_hidden`) is the server's answer for this record and role, never a list row's. Read
 * only for the record the person opened, in the charity it was opened in; the body is re-created per record and
 * charity (`UiDrawer :panel`), so its distributions, feedback and case notes are read again for each.
 */
const props = defineProps<{ panel: RecordPanel }>();

const { t } = useI18n();
const api = useApi();
const charity = useCharity();

// The panel's own charity (the one its record key carries), read at call time, never a prop a render later.
const charityId = computed(() => charity.current.value?.id ?? "");
const open = usePanelRecord<Beneficiary>(props.panel, {
  load: (id) => api.get<Beneficiary>(`/charities/${charityId.value}/beneficiaries/${id}`),
  resolveError: (err) => api.resolveError(err),
  enabled: () => charity.hasPermission("beneficiaries.view"),
});
const person = computed(() => open.record.value);
</script>

<template>
  <UiDrawer
    :open="panel.isOpen.value"
    :title="person?.full_name || t('nav.beneficiaries')"
    width-class="sm:w-[560px]"
    :panel="panel"
    @close="panel.close()"
  >
    <div class="custom-scrollbar flex-1 overflow-y-auto overscroll-contain px-v2-24 py-v2-16" data-testid="beneficiary-cam-panel">
      <UiSkeletonList v-if="open.state.value === 'loading'" variant="list" :rows="4" />
      <UiErrorState v-else-if="open.state.value === 'error'" compact :message="t('beneficiaries.cam.loadError')" @retry="open.reload()" />
      <BeneficiaryCamPanelBody v-else-if="person && charityId" :charity-id="charityId" :beneficiary="person" />
    </div>
    <div v-if="person" class="cam-panel-foot flex flex-wrap justify-end gap-v2-8">
      <NuxtLink :to="`/beneficiaries/${person.id}`" class="cam-btn cam-btn--primary cam-btn--md inline-flex items-center gap-2" data-testid="beneficiary-cam-open">
        {{ t("beneficiaries.cam.openRecord") }}
      </NuxtLink>
    </div>
  </UiDrawer>
</template>
