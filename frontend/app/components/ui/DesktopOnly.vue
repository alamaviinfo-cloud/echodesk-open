<script setup lang="ts">
import { ref } from "vue";
import { Monitor } from "lucide-vue-next";
import { useMediaQuery } from "~/composables/useMediaQuery";
import { mediaBelow } from "~/utils/breakpoints";

/**
 * A desktop-work table (the permission matrix…). From `md` up the default slot (the table) shows as is. Below `md` the `#summary` slot (optional) and a
 * "This screen is made for a computer" note show instead, with a button that shows the table anyway, so no action is lost on a
 * phone (the table then scrolls sideways inside its own box).
 */
const props = withDefaults(defineProps<{ testId?: string }>(), { testId: "desktop-only" });

const { t } = useI18n();
const phone = useMediaQuery(mediaBelow("md"));
const forced = ref(false);
</script>

<template>
  <div v-if="phone && !forced" class="space-y-v2-12" :data-testid="`${props.testId}-phone`">
    <slot name="summary" />
    <div role="note" class="flex items-start gap-v2-12 rounded-v2-lg border border-v2-border bg-v2-subtle p-v2-12">
      <Monitor class="mt-v2-4 size-4 shrink-0 text-v2-muted" aria-hidden="true" />
      <div class="min-w-0 flex-1">
        <p class="text-v2-body font-v2-strong text-v2-strong">{{ t("ui.desktopOnly.title") }}</p>
        <p class="text-v2-body-sm text-v2-muted">{{ t("ui.desktopOnly.hint") }}</p>
        <button
          type="button"
          class="mt-v2-8 rounded-v2-sm text-v2-body-sm font-v2-strong text-v2-brand-text hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :data-testid="`${props.testId}-show`"
          @click="forced = true"
        >{{ t("ui.desktopOnly.show") }}</button>
      </div>
    </div>
  </div>
  <slot v-else />
</template>
