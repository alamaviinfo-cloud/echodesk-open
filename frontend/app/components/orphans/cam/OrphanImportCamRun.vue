<script setup lang="ts">
import { FlaskConical, Upload } from "lucide-vue-next";
import type { ImportResult } from "~/types/orphans";
import type { DuplicateMode } from "~/utils/orphanImport";
import OrphanImportOptions from "~/components/orphans/OrphanImportOptions.vue";
import OrphanImportResult from "~/components/orphans/OrphanImportResult.vue";

/**
 * Glass wizard, last step "Import": the duplicate choice, "Try" (the dry
 * run, nothing saved) and the one primary "Import N files", N being what the dry run would open. The import is offered
 * only after a dry run of exactly these columns and this choice (`useOrphanImport` drops the trial on any change).
 */
defineProps<{
  duplicateMode: DuplicateMode;
  /** Update mode: the import also updates existing files, so the button counts both. */
  update?: boolean;
  duplicates: number;
  trial: ImportResult | null;
  busy: string;
  ready: boolean;
  canImport: boolean;
}>();
const emit = defineEmits<{ duplicate: [mode: DuplicateMode]; try: []; commit: [] }>();
const { t } = useI18n();
</script>

<template>
  <div class="space-y-v2-16" data-testid="import-cam-run">
    <OrphanImportOptions :model-value="duplicateMode" :duplicates="duplicates" :disabled="!!busy" @update:model-value="emit('duplicate', $event)" />
    <div class="flex flex-wrap items-center gap-v2-8">
      <UiButton variant="outline" :loading="busy === 'trial'" :disabled="!ready || !!busy" data-testid="import-try" @click="emit('try')">
        <FlaskConical class="size-4" aria-hidden="true" /> {{ t("orphans.import.cam.try") }}
      </UiButton>
      <UiButton :loading="busy === 'commit'" :disabled="!canImport || !!busy" data-testid="import-commit" @click="emit('commit')">
        <Upload class="size-4" aria-hidden="true" />
        {{ !trial ? t("orphans.import.run.commit") : update ? t("orphans.import.cam.commitUpdateN", { created: trial.created, updated: trial.updated }) : t("orphans.import.cam.commitN", { n: trial.created }) }}
      </UiButton>
    </div>
    <p class="text-v2-body-sm text-v2-muted" data-testid="import-run-hint">
      {{ !trial ? t("orphans.import.run.tryFirst") : update ? t("orphans.import.run.willUpdate", { created: trial.created, updated: trial.updated, unchanged: trial.unchanged }) : t("orphans.import.run.willCreate", { n: trial.created }) }}
    </p>
    <OrphanImportResult v-if="trial" :result="trial" />
  </div>
</template>
