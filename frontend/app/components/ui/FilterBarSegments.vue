<script setup lang="ts">
import { computed, useId } from "vue";
import UiCamGlide from "~/components/ui/CamGlide.vue";
import UiStatusRing from "~/components/ui/StatusRing.vue";
import type { FilterDef, FilterValue } from "~/utils/filterBar";

type ChipsDef = Extract<FilterDef, { type: "chips" }>;

/**
 * A single-choice chip filter as one segmented control: a tinted track with the chosen
 * option raised on it. One option is always shown chosen: the filter's `defaultValue` or a leading "All" when nothing
 * is set. Choosing the default (or "All") clears the key, so the URL stays clean and the filter count stays honest.
 */
const props = defineProps<{ def: ChipsDef; value: FilterValue | undefined }>();
const emit = defineEmits<{ set: [value: string | undefined] }>();
const { t } = useI18n();
/** The chosen option's thumb glides between the options of this one filter. */
const glideGroup = `segment-${useId()}`;

const current = computed(() => (typeof props.value === "string" && props.value ? props.value : props.def.defaultValue ?? ""));
const segments = computed(() => [
  ...(props.def.defaultValue ? [] : [{ value: "", label: t("ui.filterBar.all"), family: undefined }]),
  ...props.def.options,
]);

function choose(value: string) {
  emit("set", !value || value === props.def.defaultValue ? undefined : value);
}
</script>

<template>
  <div role="group" :aria-label="def.label" class="cam-segmented inline-flex flex-wrap items-center" :data-testid="`filter-${def.key}`">
    <button
      v-for="segment in segments"
      :key="segment.value || 'all'"
      type="button"
      class="cam-segment cam-segment--filter cam-segment--glide inline-flex items-center"
      :aria-pressed="current === segment.value"
      :data-testid="`filter-${def.key}-${segment.value || 'all'}`"
      @click="choose(segment.value)"
    >
      <UiCamGlide v-if="current === segment.value" :group="glideGroup" easing="--cam-ease-spring-firm" class="cam-segment-thumb" />
      <UiStatusRing v-if="segment.family" :family="segment.family" />
      {{ segment.label }}
    </button>
  </div>
</template>
