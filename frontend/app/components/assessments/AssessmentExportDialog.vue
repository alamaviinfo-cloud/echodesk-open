<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Download, ShieldAlert } from "lucide-vue-next";
import type { AssessmentListFilters } from "~/types/assessments";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";

/**
 * Export of the filtered list (managers): CSV or XLSX without sensitive and special columns. "With sensitive columns"
 * only for `export_sensitive` + `view_sensitive` and with a reason (the server logs it); a special group's columns
 * join only for its readers (`view_identity`, `view_health`, `view_protection`). GPS, signature and document number
 * never leave.
 */
const props = defineProps<{ open: boolean; filters: AssessmentListFilters }>();
const emit = defineEmits<{ close: [] }>();
const { t } = useI18n();
const toast = useToast();
const charity = useCharity();
const assessments = useAssessmentsApi();
const format = ref<"xlsx" | "csv">("xlsx");
const sensitive = ref(false);
const reason = ref("");
const busy = ref(false);
const mayIncludeSensitive = computed(() => charity.hasPermission("assessments.export_sensitive") && charity.hasPermission("assessments.view_sensitive"));
const reasonOk = computed(() => !sensitive.value || reason.value.trim().length >= 3);

watch(() => props.open, (open) => {
  if (!open) return;
  sensitive.value = false;
  reason.value = "";
});

async function run() {
  if (!reasonOk.value || busy.value) return;
  busy.value = true;
  try {
    await assessments.exportFile(props.filters, { format: format.value, includeSensitive: sensitive.value, reason: reason.value.trim() });
    emit("close");
  } catch (err) {
    toast.error(assessments.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" :title="t('assessments.export.title')" :description="t('assessments.export.hint')" @close="emit('close')">
    <div class="space-y-v2-16">
      <UiFormField :label="t('assessments.export.format')">
        <UiSelect v-model="format" :options="[{ value: 'xlsx', label: 'XLSX' }, { value: 'csv', label: 'CSV' }]" />
      </UiFormField>
      <template v-if="mayIncludeSensitive">
        <label class="flex min-h-11 items-start gap-v2-8 text-sm">
          <input v-model="sensitive" type="checkbox" class="mt-1 size-4 accent-primary-600" data-testid="export-sensitive">
          <span>
            <span class="font-medium">{{ t("assessments.export.sensitive") }}</span>
            <span class="block text-v2-muted">{{ t("assessments.export.sensitiveHint") }}</span>
          </span>
        </label>
        <UiFormField v-if="sensitive" :label="t('assessments.export.reason')" required :hint="t('assessments.export.reasonHint')">
          <UiInput v-model="reason" maxlength="500" />
        </UiFormField>
        <p v-if="sensitive" class="flex items-start gap-v2-8 text-sm text-v2-waiting"><ShieldAlert class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("assessments.export.logged") }}</p>
      </template>
    </div>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton :disabled="!reasonOk" :loading="busy" data-testid="export-run" @click="run"><Download class="size-4" aria-hidden="true" /> {{ t("assessments.export.run") }}</UiButton>
    </template>
  </UiModal>
</template>
