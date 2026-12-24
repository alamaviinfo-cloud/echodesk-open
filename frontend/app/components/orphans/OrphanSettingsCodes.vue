<script setup lang="ts">
import { computed } from "vue";
import type { SettingsDraft, SettingsField } from "~/utils/orphanSettings";
import { cleanPrefix, fileNumberExample, validPrefix } from "~/utils/orphanSettings";

// The file number (prefix + counter). It is stored on the file when it is handed out: a change here reaches only new
// numbers.
const props = defineProps<{ errors: Partial<Record<SettingsField, string>>; nextFileNumber: number; savedPrefix: string }>();
const draft = defineModel<SettingsDraft>("draft", { required: true });

const { t } = useI18n();
// The sample follows what is typed while it is valid, else what is saved.
const prefixShown = computed(() => (validPrefix(draft.value.file_prefix) ? cleanPrefix(draft.value.file_prefix) : props.savedPrefix));
const nextNumber = computed(() => fileNumberExample(prefixShown.value, props.nextFileNumber));

function setPrefix(value: string) {
  draft.value.file_prefix = value.toUpperCase();
}
</script>

<template>
  <UiSection :title="t('orphans.settings.codes.title')" :description="t('orphans.settings.codes.description')" data-testid="settings-codes">
    <div class="space-y-v2-16">
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('orphans.settings.codes.prefix')" :hint="t('orphans.settings.codes.prefixHint')" :error="errors.file_prefix" required>
          <UiInput :model-value="draft.file_prefix" maxlength="6" autocapitalize="characters" autocomplete="off" data-testid="settings-prefix" @update:model-value="setPrefix" />
        </UiFormField>
        <div class="space-y-v2-4">
          <p class="text-v2-body-sm text-v2-muted">{{ t("orphans.settings.codes.nextNumber") }}</p>
          <p class="font-mono text-v2-title-sm text-v2-strong" data-testid="settings-next-number">{{ nextNumber }}</p>
        </div>
      </div>
    </div>
  </UiSection>
</template>
