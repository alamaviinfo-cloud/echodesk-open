<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from "vue";

// Inline-editable task title: grows with its text, Enter saves, Esc reverts.
const props = defineProps<{ title: string; readonly?: boolean; completed?: boolean }>();
const emit = defineEmits<{ save: [title: string] }>();

const { t } = useI18n();
const el = ref<HTMLTextAreaElement | null>(null);
const draft = ref(props.title);
let cancelling = false;

function resize() {
  const area = el.value;
  if (!area) return;
  area.style.height = "auto";
  area.style.height = `${area.scrollHeight}px`;
}

function isFocused(): boolean {
  return !!el.value && document.activeElement === el.value;
}

// A background refresh must not overwrite what the user is typing.
watch(
  () => props.title,
  (title) => {
    if (isFocused() && draft.value !== title) return;
    draft.value = title;
    void nextTick(resize);
  },
);

onMounted(resize);

function commit() {
  if (cancelling) {
    cancelling = false;
    return;
  }
  const next = draft.value.replace(/\s+/g, " ").trim();
  if (!next) {
    draft.value = props.title;
    void nextTick(resize);
    return;
  }
  if (next !== props.title) emit("save", next);
}

/** Esc while editing: revert instead of closing the panel. Returns whether it handled Esc. */
function cancelIfEditing(): boolean {
  if (!isFocused() || draft.value === props.title) return false;
  cancelling = true;
  draft.value = props.title;
  el.value?.blur();
  void nextTick(resize);
  return true;
}

defineExpose({ cancelIfEditing, commit });
</script>

<template>
  <textarea
    ref="el"
    v-model="draft"
    rows="1"
    data-testid="task-title-input"
    :aria-label="t('tasks.titleLabel')"
    class="block w-full resize-none overflow-hidden rounded-md border-0 bg-transparent p-0 text-xl font-bold tracking-tight focus:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-4"
    :class="completed ? 'text-slate-500 line-through' : 'text-foreground'"
    :readonly="readonly"
    @input="resize"
    @blur="commit"
    @keydown.enter.exact.prevent="el?.blur()"
  />
</template>
