<script setup lang="ts">
import { useId } from "vue";
import { useCamUi } from "~/composables/useCamUi";

interface CheckboxOption {
  value: string;
  label: string;
  description?: string;
}

const props = defineProps<{
  modelValue: string[];
  options: CheckboxOption[];
  disabled?: boolean;
}>();

const emit = defineEmits<{ "update:modelValue": [value: string[]] }>();
// Each box names itself with its option's label (and its description as the description), never its value.
const base = useId();
// Option rows and boxes from `cam-ui.css`.
const cam = useCamUi();

function toggle(value: string) {
  const set = new Set(props.modelValue);
  if (set.has(value)) set.delete(value);
  else set.add(value);
  emit("update:modelValue", [...set]);
}

function isChecked(value: string): boolean {
  return props.modelValue.includes(value);
}
</script>

<template>
  <div class="space-y-2">
    <label
      v-for="(opt, index) in options"
      :key="opt.value"
      :class="[cam ? 'flex cursor-pointer items-start gap-3 cam-choice' : 'flex cursor-pointer items-start gap-3 rounded-lg border border-border p-3 transition-colors duration-150 hover:border-primary-300 hover:bg-primary-50/40 has-[:checked]:border-primary-300 has-[:checked]:bg-primary-50/50', { 'opacity-50 cursor-not-allowed': disabled }]"
    >
      <input
        type="checkbox"
        :checked="isChecked(opt.value)"
        :disabled="disabled"
        :aria-labelledby="`${base}-${index}`"
        :aria-describedby="opt.description ? `${base}-${index}-description` : undefined"
        :class="cam ? 'cam-check' : 'mt-0.5 size-4 rounded border-input text-primary-600 accent-primary-600 focus-visible:ring-2 focus-visible:ring-ring'"
        @change="toggle(opt.value)"
      />
      <div class="flex-1 min-w-0">
        <span :id="`${base}-${index}`" class="text-sm font-medium">{{ opt.label }}</span>
        <p v-if="opt.description" :id="`${base}-${index}-description`" class="text-xs text-muted-foreground mt-0.5">{{ opt.description }}</p>
      </div>
    </label>
  </div>
</template>
