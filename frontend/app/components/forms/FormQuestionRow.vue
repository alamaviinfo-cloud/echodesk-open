<script setup lang="ts">
import { ArrowDown, ArrowUp, Database, Lock, ShieldAlert, Trash2 } from "lucide-vue-next";
import type { ApplicationCatalogField } from "~/types/applications";
import {
  CANONICAL_TYPES, CHOICE_CANONICAL, formatQuestionOptions, parseQuestionOptions, questionProblems, type FormQuestion,
} from "~/utils/formQuestions";
import ApplicationChoiceSubset from "~/components/applications/ApplicationChoiceSubset.vue";

// One question of the editor: wording, type, help, options, required, the
// "sensitive" mark and the record field it fills. A record field's type and sensitivity come from the record.
const props = defineProps<{
  question: FormQuestion;
  index: number;
  count: number;
  showErrors: boolean;
  catalog: ApplicationCatalogField[];
  canRemove: boolean;
}>();
const emit = defineEmits<{ move: [delta: -1 | 1]; remove: [] }>();

const { t } = useI18n();
const optionsText = ref(formatQuestionOptions(props.question.options));
const problems = computed(() => (props.showErrors ? questionProblems(props.question) : { label: "", options: "" }));
/** Fixed choices of a record field are not written here; the form may leave some out. */
const fixedChoices = computed(() => (props.question.maps_to ? props.catalog.find((c) => c.key === props.question.maps_to)?.choices ?? [] : []));
const showOptions = computed(() => CHOICE_CANONICAL.has(props.question.type) && !fixedChoices.value.length);

watch(optionsText, (value) => (props.question.options = parseQuestionOptions(value)));
watch(() => props.question.type, () => {
  if (!props.question.maps_to) props.question.sensitive = props.question.is_sensitive;
});
function setSensitive(value: boolean) {
  props.question.is_sensitive = value;
  props.question.sensitive = value;
}
</script>

<template>
  <li
    class="space-y-3 rounded-v2-md border bg-v2-surface p-v2-12"
    :class="problems.label || problems.options ? 'border-v2-problem-border bg-v2-problem-surface' : 'border-v2-border'"
    data-testid="question-row"
  >
    <div class="flex flex-wrap items-center gap-2 text-xs">
      <span class="font-semibold tabular-nums text-v2-muted">{{ index + 1 }}.</span>
      <UiBadge v-if="question.maps_to" variant="primary"><Database class="size-3" aria-hidden="true" /> {{ t(`applications.std.${question.maps_to}`) }}</UiBadge>
      <UiBadge v-if="question.sensitive" variant="warning"><ShieldAlert class="size-3" aria-hidden="true" /> {{ t("forms.editor.sensitive") }}</UiBadge>
      <UiBadge v-if="question.locked"><Lock class="size-3" aria-hidden="true" /> {{ t("forms.editor.locked") }}</UiBadge>
      <div class="ml-auto flex gap-1">
        <UiIconButton size="sm" variant="ghost" :label="t('forms.editor.moveUp')" :disabled="index === 0" @click="emit('move', -1)"><ArrowUp class="size-4" /></UiIconButton>
        <UiIconButton size="sm" variant="ghost" :label="t('forms.editor.moveDown')" :disabled="index === count - 1" @click="emit('move', 1)"><ArrowDown class="size-4" /></UiIconButton>
        <UiIconButton size="sm" variant="danger" :label="t('forms.editor.remove')" :disabled="question.locked || !canRemove" data-testid="question-remove" @click="emit('remove')"><Trash2 class="size-4" /></UiIconButton>
      </div>
    </div>
    <div class="grid gap-3 sm:grid-cols-2">
      <UiFormField :label="t('forms.editor.question')" required :error="problems.label ? t(problems.label) : undefined">
        <UiInput v-model="question.label" maxlength="200" data-testid="question-label" />
      </UiFormField>
      <UiFormField v-if="!question.maps_to" :label="t('forms.editor.type')">
        <select v-model="question.type" class="ui-select" data-testid="question-type">
          <option v-for="type in CANONICAL_TYPES" :key="type" :value="type">{{ t(`forms.types.${type}`) }}</option>
        </select>
      </UiFormField>
      <UiFormField :label="t('forms.editor.help')" class="sm:col-span-2">
        <UiInput v-model="question.help_text" maxlength="300" :placeholder="t('forms.editor.helpPlaceholder')" />
      </UiFormField>
      <UiFormField
        v-if="showOptions"
        :label="t('forms.editor.options')"
        :hint="t('forms.editor.optionsHintLines')"
        :error="problems.options ? t(problems.options) : undefined"
        class="sm:col-span-2"
      >
        <UiTextarea v-model="optionsText" :rows="3" data-testid="question-options" />
      </UiFormField>
      <ApplicationChoiceSubset v-if="fixedChoices.length" v-model="question.options" :maps-to="question.maps_to" :choices="fixedChoices" class="sm:col-span-2" />
    </div>
    <div class="flex flex-wrap gap-x-5 gap-y-2 text-sm">
      <label class="inline-flex min-h-11 items-center gap-2 sm:min-h-0">
        <input v-model="question.required" type="checkbox" class="size-4" :disabled="question.locked" data-testid="question-required" /> {{ t("forms.editor.required") }}
      </label>
      <label v-if="!question.maps_to" class="inline-flex min-h-11 items-center gap-2 sm:min-h-0">
        <input :checked="question.is_sensitive" type="checkbox" class="size-4" data-testid="question-sensitive" @change="setSensitive(($event.target as HTMLInputElement).checked)" />
        {{ t("forms.editor.markSensitive") }}
      </label>
    </div>
  </li>
</template>
