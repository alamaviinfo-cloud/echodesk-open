<script setup lang="ts">
import { Check, RotateCcw } from "lucide-vue-next";
import type { ImportResult } from "~/types/orphans";
import { useCamCountUp } from "~/composables/useCamCountUp";
import OrphanImportResult from "~/components/orphans/OrphanImportResult.vue";

/**
 * The import's finish. The check sends one echo ring and the
 * number of opened files counts up (the moving number is hidden from assistive technology; the result below says it
 * once). The result keeps its links; undoing the batch stays the explicit "Undo" of its row in the earlier imports,
 * never a toast.
 */
const props = defineProps<{ result: ImportResult }>();
const emit = defineEmits<{ again: [] }>();
const { t } = useI18n();
const fmt = useFormat();
const shown = useCamCountUp(() => props.result.created);
</script>

<template>
  <section class="space-y-v2-16" data-testid="import-cam-done">
    <div class="flex items-center gap-v2-16">
      <span class="cam-import-done" aria-hidden="true"><Check class="size-6" /></span>
      <p class="min-w-0" aria-hidden="true">
        <span class="block text-v2-display font-v2-strong tabular-nums text-v2-strong" data-testid="import-cam-count">{{ fmt.number(shown) }}</span>
        <span class="block text-v2-body-sm text-v2-muted">{{ t("orphans.import.cam.created") }}</span>
      </p>
    </div>
    <OrphanImportResult :result="result" />
    <UiButton variant="outline" data-testid="import-cam-again" @click="emit('again')">
      <RotateCcw class="size-4" aria-hidden="true" /> {{ t("orphans.import.cam.again") }}
    </UiButton>
  </section>
</template>
