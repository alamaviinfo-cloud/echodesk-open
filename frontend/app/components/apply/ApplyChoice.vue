<script setup lang="ts">
import { Check } from "lucide-vue-next";

// Large tappable choices (radio or checkbox) for the public form — easier than a dropdown on a phone.
const props = defineProps<{
  options: { value: string; label: string }[];
  modelValue: string | string[];
  name: string;
  multiple?: boolean;
  /** Side by side (yes / no). */
  inline?: boolean;
  disabled?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: string | string[]] }>();

const chosen = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : [props.modelValue].filter(Boolean)));

function pick(value: string, checked: boolean) {
  if (!props.multiple) {
    emit("update:modelValue", value);
    return;
  }
  const rest = chosen.value.filter((v) => v !== value);
  emit("update:modelValue", checked ? [...rest, value] : rest);
}
</script>

<template>
  <div :class="inline ? 'grid grid-cols-2 gap-2' : 'grid gap-2'">
    <label
      v-for="option in options"
      :key="option.value"
      class="flex min-h-12 cursor-pointer items-center gap-3 rounded-xl border px-3.5 py-2.5 text-base transition-colors duration-150 has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-primary-300"
      :class="chosen.includes(option.value) ? 'border-primary-500 bg-primary-50 text-primary-900' : 'border-border bg-card text-slate-700 hover:bg-muted'"
    >
      <input
        :type="multiple ? 'checkbox' : 'radio'"
        :name="name"
        :value="option.value"
        :checked="chosen.includes(option.value)"
        :disabled="disabled"
        class="sr-only"
        @change="pick(option.value, ($event.target as HTMLInputElement).checked)"
      />
      <span
        class="grid size-5 shrink-0 place-items-center border-2"
        :class="[
          multiple ? 'rounded-md' : 'rounded-full',
          chosen.includes(option.value) ? 'border-primary-600 bg-primary-600 text-white' : 'border-slate-300 bg-white',
        ]"
        aria-hidden="true"
      >
        <Check v-if="chosen.includes(option.value)" class="size-3.5" />
      </span>
      <span class="min-w-0 flex-1 leading-snug">{{ option.label }}</span>
    </label>
  </div>
</template>
