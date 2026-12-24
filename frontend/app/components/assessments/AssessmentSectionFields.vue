<script setup lang="ts">
import { computed } from "vue";
import { Info } from "lucide-vue-next";
import type { AssessmentField } from "~/types/assessments";
import { fieldShown, type SectionDef } from "~/utils/assessments/choices";
import type { AnswerData, FormErrors, FormValue } from "~/utils/assessments/form";
import AssessmentFieldInput from "~/components/assessments/AssessmentFieldInput.vue";

/** The questions of one section (office page and phone step); hidden questions (their `when`) are not shown. */
const props = defineProps<{ section: SectionDef; data: AnswerData; errors: FormErrors }>();
const emit = defineEmits<{ set: [key: AssessmentField, value: FormValue] }>();
const { t } = useI18n();
const shown = computed(() => props.section.fields.filter((def) => fieldShown(def, props.data)));
const note = computed(() => {
  if (props.section.key === "protection") return t("assessments.form.protectionNote");
  if (props.section.key === "legal" && props.data.legal_status === "prefer_not_to_say") return t("assessments.form.legalNotShared");
  if (props.section.key === "empowerment") return t("assessments.form.youthNeedsNote");
  return "";
});
</script>

<template>
  <div class="space-y-v2-16">
    <p v-if="note" class="flex items-start gap-v2-8 rounded-v2-md border border-v2-border bg-v2-subtle px-v2-12 py-v2-8 text-sm text-v2-text" :data-testid="`assessment-note-${section.key}`">
      <Info class="mt-0.5 size-4 shrink-0 text-v2-muted" aria-hidden="true" /> {{ note }}
    </p>
    <div class="grid gap-v2-16 sm:grid-cols-2">
      <AssessmentFieldInput
        v-for="def in shown"
        :key="def.key"
        :def="def"
        :model-value="data[def.key]"
        :error="errors[def.key] ? t(errors[def.key]!) : undefined"
        @update:model-value="emit('set', def.key, $event)"
      />
    </div>
  </div>
</template>
