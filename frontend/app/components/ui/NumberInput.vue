<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import { cn } from "~/utils/cn";
import { useCamUi } from "~/composables/useCamUi";
import { parseLocaleNumber } from "~/utils/number";

const props = withDefaults(
  defineProps<{
    /** Canonical value as the API speaks it ("1500.50"), or null when empty. */
    modelValue: string | number | null | undefined;
    decimals?: number;
    disabled?: boolean;
    placeholder?: string;
    /** Borderless variant for dense editable tables. */
    bare?: boolean;
    /**
     * Money shows a fixed number of decimals ("12,50"). Turn off for rates and
     * ratios ("36,2541"): up to `decimals` digits, no trailing zeros.
     */
    padDecimals?: boolean;
    /** Turn off for a year: "1986", not "1,986". */
    grouping?: boolean;
    class?: string;
  }>(),
  { decimals: 2, padDecimals: true, grouping: true },
);

const emit = defineEmits<{ "update:modelValue": [value: string | null] }>();

const { locale, t } = useI18n();
const tag = computed(() => (locale.value === "tr" ? "tr-TR" : "en-GB"));
const focused = ref(false);
const text = ref("");
const invalid = ref(false);
const input = ref<HTMLInputElement | null>(null);

// Unreadable text keeps the last good value in the model, so a form must not submit it as if it were the new
// one: the browser's own validation stops the submit (Enter or a click) until the text reads. Leaving the field
// keeps the text and the mark, so what is on screen is never a value that is not the one saved.
watch(invalid, (bad) => input.value?.setCustomValidity(bad ? t("common.numberInvalid") : ""));

function display(value: string | number | null | undefined, grouped: boolean): string {
  if (value === null || value === undefined || value === "") return "";
  const n = Number(value);
  if (!Number.isFinite(n)) return String(value);
  return new Intl.NumberFormat(tag.value, {
    minimumFractionDigits: grouped && props.padDecimals ? props.decimals : 0,
    maximumFractionDigits: props.decimals,
    useGrouping: grouped && props.grouping,
  }).format(n);
}

// While the field has focus the user's text is the source of truth, so a
// server response that arrives mid-typing can't overwrite it.
watch(
  [() => props.modelValue, tag],
  ([value]) => {
    if (focused.value) return;
    // A new value from outside (a reset, a prefill) replaces unreadable text too.
    invalid.value = false;
    text.value = display(value, true);
  },
  { immediate: true },
);

function onFocus(event: FocusEvent) {
  focused.value = true;
  if (!invalid.value) text.value = display(props.modelValue, false);
  const input = event.target as HTMLInputElement;
  void nextTick(() => input.select());
}

function onBlur() {
  focused.value = false;
  if (!invalid.value) text.value = display(props.modelValue, true);
}

function onInput(event: Event) {
  text.value = (event.target as HTMLInputElement).value;
  if (text.value.trim() === "") {
    invalid.value = false;
    emit("update:modelValue", null);
    return;
  }
  const parsed = parseLocaleNumber(text.value, locale.value);
  invalid.value = parsed === null;
  if (parsed === null) return;
  const fixed = parsed.toFixed(props.decimals);
  emit("update:modelValue", props.padDecimals ? fixed : String(Number(fixed)));
}
// A standalone field takes the glass field look; `bare` (inside tables) the quiet
// in-cell look.
const cam = useCamUi();
</script>

<template>
  <input
    ref="input"
    type="text"
    inputmode="decimal"
    autocomplete="off"
    :value="text"
    :disabled="disabled"
    :placeholder="placeholder"
    :aria-invalid="invalid || undefined"
    :class="cam ? cn('w-full text-right tabular-nums', bare ? 'cam-input-bare' : 'cam-input', $props.class) : cn(
      'w-full text-right tabular-nums text-sm transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-60',
      bare
        ? 'min-w-[6rem] rounded-md border border-transparent bg-transparent px-1.5 py-1 hover:border-input focus:border-primary-400 focus:bg-field focus:outline-none focus:ring-2 focus:ring-ring'
        : 'h-10 rounded-lg border border-input bg-field px-3 shadow-sm focus-visible:border-primary-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
      invalid && 'border-red-400 focus:border-red-500 focus:ring-red-200',
      $props.class,
    )"
    @focus="onFocus"
    @blur="onBlur"
    @input="onInput"
  />
</template>
