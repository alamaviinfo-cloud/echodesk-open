<script setup lang="ts">
import { X } from "lucide-vue-next";
import { useCamUi } from "~/composables/useCamUi";

const props = withDefaults(
  defineProps<{
    modelValue: string[];
    placeholder?: string;
    disabled?: boolean;
  }>(),
  { placeholder: "", disabled: false },
);

const emit = defineEmits<{ "update:modelValue": [value: string[]] }>();

const { t } = useI18n();
// The box takes the field look, tags the brand chip.
const cam = useCamUi();
const draft = ref("");

function addTag() {
  const value = draft.value.trim();
  if (!value) return;
  if (props.modelValue.includes(value)) {
    draft.value = "";
    return;
  }
  emit("update:modelValue", [...props.modelValue, value]);
  draft.value = "";
}

function removeTag(index: number) {
  const next = [...props.modelValue];
  next.splice(index, 1);
  emit("update:modelValue", next);
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === "Enter" || e.key === ",") {
    e.preventDefault();
    addTag();
  } else if (e.key === "Backspace" && !draft.value && props.modelValue.length > 0) {
    removeTag(props.modelValue.length - 1);
  }
}
</script>

<template>
  <div
    :class="[cam ? 'flex flex-wrap items-center gap-1.5 cam-input cam-input--box' : 'flex min-h-10 flex-wrap items-center gap-1.5 rounded-lg border border-input bg-field p-1.5 shadow-sm transition-colors duration-150 focus-within:border-primary-400 focus-within:ring-2 focus-within:ring-ring', { 'opacity-50': disabled }]"
  >
    <span
      v-for="(tag, idx) in modelValue"
      :key="tag + idx"
      :class="cam ? 'inline-flex items-center gap-1 cam-tag' : 'inline-flex items-center gap-1 rounded-md bg-primary-100 px-2 py-0.5 text-xs font-medium text-primary-700'"
    >
      {{ tag }}
      <button
        v-if="!disabled"
        type="button"
        :class="cam ? 'grid place-items-center cam-tag-remove' : '-mr-0.5 grid size-5 place-items-center rounded text-primary-500 hover:bg-primary-200 hover:text-primary-800'"
        :aria-label="t('common.removeItem', { name: tag })"
        @click="removeTag(idx)"
      >
        <X class="size-3" />
      </button>
    </span>
    <input
      v-model="draft"
      type="text"
      :disabled="disabled"
      :placeholder="modelValue.length === 0 ? placeholder || t('common.tagPlaceholder') : ''"
      class="min-w-[8rem] flex-1 border-0 bg-transparent px-1 text-base focus:outline-none disabled:opacity-50 sm:text-sm"
      @keydown="onKeydown"
      @blur="addTag"
    />
  </div>
</template>
