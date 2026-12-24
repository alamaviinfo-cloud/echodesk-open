<script setup lang="ts">
import { computed, type Component } from "vue";
import { STATUS_FAMILY_STYLE, type StatusFamily } from "~/utils/status";
import { useCamUi } from "~/composables/useCamUi";
import UiStatusRing from "~/components/ui/StatusRing.vue";
import { STATUS_CAM_CLASS } from "~/utils/statusRing";

/**
 * One status badge: the word plus the family's icon, never colour alone.
 * Module badges (`*StatusBadge`) only map their statuses to a family.
 */
const props = withDefaults(defineProps<{
  family: StatusFamily;
  label: string;
  /** Overrides the family's icon. */
  icon?: Component;
  size?: "sm" | "md";
}>(), { size: "sm", icon: undefined });

const style = computed(() => STATUS_FAMILY_STYLE[props.family] ?? STATUS_FAMILY_STYLE.draft);
const sizeClass = computed(() => (props.size === "md" ? "px-2.5 py-1 text-v2-body-sm" : "px-2 py-0.5 text-v2-caption"));
// The family's shape plus the word in the family's text colour, no pill.
const cam = useCamUi();
const camFamily = computed<StatusFamily>(() => (props.family in STATUS_FAMILY_STYLE ? props.family : "draft"));
</script>

<template>
  <span
    v-if="cam"
    class="cam-state"
    :class="[STATUS_CAM_CLASS[camFamily], size === 'md' && 'cam-state--md']"
    :data-status-family="family"
  >
    <component :is="icon" v-if="icon" class="cam-state-ring" aria-hidden="true" />
    <UiStatusRing v-else :family="camFamily" />
    {{ label }}
  </span>
  <span
    v-else
    class="inline-flex items-center gap-1 whitespace-nowrap rounded-full border font-v2-strong"
    :class="[style.classes, sizeClass]"
    :data-status-family="family"
  >
    <component :is="icon ?? style.icon" class="size-3.5 shrink-0" aria-hidden="true" />
    {{ label }}
  </span>
</template>
