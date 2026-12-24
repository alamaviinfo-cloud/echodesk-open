<script setup lang="ts">
import { computed } from "vue";
import { Info } from "lucide-vue-next";
import type { PhotoImportDraft } from "~/types/photoImport";
import { issueKey } from "~/utils/photoImport";

/**
 * What the person should know before going through the fields: the status rule for a list (files open as candidates
 * unless the approver may decide), a page that does not look like the chosen document type, and the draft's own
 * messages (a list cut at its row limit, problems of the whole draft).
 */
const props = defineProps<{ draft: PhotoImportDraft }>();
const { t } = useI18n();

const rule = computed(() => {
  const statusRule = props.draft.status_rule;
  if (!statusRule) return "";
  return statusRule.keeps_status ? t("photoImport.notes.keepsStatus") : t("photoImport.notes.candidates");
});
const mismatch = computed(() => props.draft.mode === "document" && !props.draft.matches_type);
const text = (code: string) => t(issueKey(props.draft.mode, code), { code });
// As an error the mismatch means the replacement is refused: the banner above already says the page looks wrong.
const errorText = (code: string) => (code === "doc_type_mismatch" ? t("photoImport.notes.mismatchCannotReplace") : text(code));
const warnings = computed(() => props.draft.validation.warnings.filter((issue) => !(mismatch.value && issue.code === "doc_type_mismatch")));
</script>

<template>
  <div class="space-y-v2-8" data-testid="photo-import-notes">
    <p class="flex items-start gap-v2-8 text-v2-body-sm text-v2-muted">
      <Info class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("photoImport.notes.howTo") }}
    </p>
    <p v-if="rule" class="rounded-v2-md border border-v2-border bg-v2-subtle px-v2-12 py-v2-8 text-v2-body-sm" data-testid="photo-import-status-rule">{{ rule }}</p>
    <p v-if="mismatch" class="rounded-v2-md border border-v2-waiting-border bg-v2-waiting-surface px-v2-12 py-v2-8 text-v2-body-sm text-v2-waiting" role="alert" data-testid="photo-import-mismatch">
      {{ t("photoImport.issues.doc_type_mismatch") }}
    </p>
    <ul v-if="draft.validation.errors.length || warnings.length" class="space-y-v2-4 text-v2-body-sm">
      <li v-for="(issue, i) in draft.validation.errors" :key="`e${i}`" class="text-v2-problem" role="alert">{{ errorText(issue.code) }}</li>
      <li v-for="(issue, i) in warnings" :key="`w${i}`" class="text-v2-waiting">{{ text(issue.code) }}</li>
    </ul>
  </div>
</template>
