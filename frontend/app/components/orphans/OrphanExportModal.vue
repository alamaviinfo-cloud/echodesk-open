<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useOrphans } from "~/composables/useOrphans";
import { useOrphanStepUp } from "~/composables/useOrphanStepUp";
import OrphanStepUpModal from "~/components/orphans/OrphanStepUpModal.vue";

// The list as a spreadsheet: safe fields by default. Identity columns only for `orphans.identity` holders, after the
// step-up and with a reason; every file in it is written to the access log.
const props = defineProps<{ open: boolean; identity: boolean }>();
const emit = defineEmits<{ close: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const orphans = useOrphans();
const stepUp = useOrphanStepUp();
const withIdentity = ref(false);
const reason = ref("");
const busy = ref(false);
const reasonError = computed(() => (withIdentity.value && reason.value.trim().length < 5 ? t("orphans.export.reasonHint") : ""));

watch(() => props.open, () => {
  withIdentity.value = false;
  reason.value = "";
});

async function download() {
  if (reasonError.value || busy.value) return;
  busy.value = true;
  try {
    const options = withIdentity.value ? { includeIdentity: true, reason: reason.value.trim() } : {};
    const done = await stepUp.run(async () => {
      await orphans.exportXlsx(options);
      return true;
    });
    if (done) emit("close");
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" size="sm" :title="t('orphans.export.title')" @close="emit('close')">
    <div class="space-y-v2-12">
      <p class="text-v2-body-sm text-v2-muted">{{ t("orphans.export.intro") }}</p>
      <label v-if="identity" class="flex min-h-10 items-start gap-v2-8 text-v2-body-sm">
        <input v-model="withIdentity" type="checkbox" class="mt-1 size-4" data-testid="export-identity" />
        <span>{{ t("orphans.export.withIdentity") }}<span class="block text-v2-caption text-v2-muted">{{ t("orphans.export.withIdentityHint") }}</span></span>
      </label>
      <UiFormField v-if="withIdentity" :label="t('orphans.export.reason')" required :error="reason ? reasonError : ''">
        <UiTextarea v-model="reason" :rows="2" maxlength="300" data-testid="export-reason" />
      </UiFormField>
    </div>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton :disabled="!!reasonError" :loading="busy" data-testid="export-download" @click="download">{{ t("orphans.export.download") }}</UiButton>
    </template>
  </UiModal>
  <OrphanStepUpModal :open="stepUp.open.value" @verified="stepUp.verified" @close="stepUp.cancel" />
</template>
