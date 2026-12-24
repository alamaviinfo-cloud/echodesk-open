<script setup lang="ts">
import { computed } from "vue";
import { Info } from "lucide-vue-next";
import type { ParentStatus } from "~/types/orphans";
import { classAccepted, classWords, orphanClass, orphanClasses } from "~/utils/orphans";

// The class the server will compute from the two parents' statuses (classify.orphan_class) and every programme group
// the child falls in (classify.matching_classes), shown while typing, with whether the organization takes the child
// in — any of the groups (`accepted` null = settings not loaded: no note).
const props = defineProps<{ father: ParentStatus | string; mother: ParentStatus | string; accepted: readonly string[] | null }>();

const { t } = useI18n();
const cls = computed(() => orphanClass(props.father, props.mother));
const groups = computed(() => orphanClasses(props.father, props.mother));
const accepted = computed(() => (props.accepted === null ? null : classAccepted(groups.value, props.accepted)));
</script>

<template>
  <div class="rounded-v2-md border border-v2-border bg-v2-subtle p-v2-12" role="status" aria-live="polite" data-testid="orphan-class-preview">
    <p class="text-v2-caption text-v2-muted">{{ t("orphans.classPreview.label") }}</p>
    <p class="text-v2-title-sm font-v2-strong text-v2-strong" :data-class="cls">{{ classWords(t, cls, groups) }}</p>
    <p v-if="cls === 'none'" class="mt-v2-4 flex items-start gap-v2-4 text-v2-body-sm text-v2-muted">
      <Info class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("orphans.classPreview.none") }}
    </p>
    <p v-else-if="accepted === false" class="mt-v2-4 text-v2-body-sm text-v2-waiting" data-testid="class-not-accepted">{{ t("orphans.classPreview.notAccepted") }}</p>
  </div>
</template>
