<script setup lang="ts" generic="T extends StoreItem">
import { nextTick, ref, toRaw, watch } from "vue";
import { Plus } from "lucide-vue-next";
import type { ApplicationCatalogField } from "~/types/applications";
import { moveQuestion, toQuestions, toStoreItems, type FormQuestion, type StoreItem } from "~/utils/formQuestions";
import FormQuestionPicker from "~/components/forms/FormQuestionPicker.vue";
import FormQuestionRow from "~/components/forms/FormQuestionRow.vue";

/**
 * The question editor of an application form. It takes and emits the form's own rows; the parent saves them. Each
 * question carries the row it came from, so ids, "sensitive" marks, record-field maps and anything this editor does not
 * show go back unchanged.
 */
const props = withDefaults(defineProps<{
  showErrors?: boolean;
  /** The record fields of the form's kind. */
  catalog?: ApplicationCatalogField[];
  /** New own questions start "sensitive" (aid forms). */
  sensitiveByDefault?: boolean;
}>(), { showErrors: false, catalog: () => [], sensitiveByDefault: false });
const items = defineModel<T[]>({ required: true });

const { t } = useI18n();
const picking = ref(false);
const list = ref<HTMLElement | null>(null);
const questions = ref<FormQuestion[]>(toQuestions(items.value));
let emitted: T[] | null = null;

const available = computed(() => {
  const used = new Set(questions.value.map((q) => q.maps_to).filter(Boolean));
  return props.catalog.filter((field) => !used.has(field.key));
});

// The parent replaced the list (a load, another form): start again from it. Our own emits come back (as the
// parent's reactive copy of the same array) and are left alone.
watch(items, (next) => {
  if (toRaw(next) !== emitted) questions.value = toQuestions(next);
});
watch(questions, (next) => {
  emitted = toStoreItems<T>(next);
  items.value = emitted;
}, { deep: true });

async function add(question: FormQuestion) {
  questions.value = [...questions.value, question];
  picking.value = false;
  await nextTick();
  const rows = list.value?.querySelectorAll<HTMLElement>("[data-testid=question-row]");
  rows?.[rows.length - 1]?.querySelector<HTMLInputElement>("input")?.focus();
}

function move(index: number, delta: -1 | 1) {
  questions.value = moveQuestion(questions.value, index, delta);
}

function remove(index: number) {
  questions.value = questions.value.filter((_, i) => i !== index);
}
</script>

<template>
  <section class="space-y-3" data-testid="form-question-editor">
    <p v-if="!questions.length" class="text-v2-body-sm text-v2-muted">{{ t("forms.editor.empty") }}</p>
    <ol ref="list" class="space-y-3">
      <FormQuestionRow
        v-for="(question, index) in questions"
        :key="question.uid"
        :question="question"
        :index="index"
        :count="questions.length"
        :show-errors="showErrors"
        :catalog="catalog"
        :can-remove="true"
        @move="move(index, $event)"
        @remove="remove(index)"
      />
    </ol>
    <UiButton variant="outline" type="button" class="w-full sm:w-auto" data-testid="question-add" @click="picking = true">
      <Plus class="size-4" aria-hidden="true" /> {{ t("forms.editor.add") }}
    </UiButton>
    <FormQuestionPicker v-if="picking" :open="picking" :available="available" :sensitive-by-default="sensitiveByDefault" @close="picking = false" @add="add" />
  </section>
</template>
