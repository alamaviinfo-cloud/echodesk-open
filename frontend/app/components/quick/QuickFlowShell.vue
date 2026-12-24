<script setup lang="ts">
import { nextTick, onUnmounted, ref, watch } from "vue";
import { ChevronLeft, X } from "lucide-vue-next";
import { PAGE_BACK_STATE, type PageBack } from "~/utils/pageBack";

/**
 * Frame of a quick field flow: "Geri" + step dots on top, the step's question as
 * the page heading, the step's content, and the primary action pinned to the
 * bottom (thumb zone). Centered and narrow on desktop.
 */
const props = defineProps<{
  /** Flow name ("Aid distribution"), shown above the question on wide screens. */
  title: string;
  /** This step's question — the page's only <h1>. */
  heading: string;
  hint?: string;
  /** 0-based step and number of steps for the dots; hidden when `steps` is 0. */
  step: number;
  steps: number;
  /** Shows "Geri" (previous step). */
  canBack?: boolean;
  /** Where the phone header's back arrow leaves the flow to. */
  exitTo?: string;
  /** This step's short name ("Hane"): the progress is written, "2/3 · Hane". */
  stepName?: string;
}>();

const emit = defineEmits<{ back: [] }>();
const { t } = useI18n();
const router = useRouter();
const headingEl = ref<HTMLElement | null>(null);
// V2 roles, the step written out.
const BACK = "-ms-2 inline-flex min-h-11 items-center gap-1 rounded-v2-md px-2 text-v2-body-sm font-medium text-v2-muted transition-colors duration-150 active:bg-v2-subtle focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

// Phone header: its back arrow leaves the flow (the flow asks before discarding answers).
const pageBack = useState<PageBack | null>(PAGE_BACK_STATE, () => null);
watch(() => props.exitTo, (to) => (pageBack.value = to ? { to } : null), { immediate: true });
onUnmounted(() => {
  if (pageBack.value && pageBack.value.to === props.exitTo) pageBack.value = null;
});

// Wide screens have no phone header: the first step offers "Kapat" in its place (same way out, same guard).
function leave() {
  if (typeof window !== "undefined" && window.history.state?.back) router.back();
  else if (props.exitTo) void navigateTo(props.exitTo);
}

// A new step starts at the top, and screen readers hear its question.
watch(
  () => props.step,
  () =>
    void nextTick(() => {
      document.getElementById("main-content")?.scrollTo?.({ top: 0 });
      headingEl.value?.focus({ preventScroll: true });
    }),
);
</script>

<template>
  <div class="mx-auto flex min-h-full w-full max-w-lg flex-col" data-testid="quick-flow">
    <div v-if="canBack || steps > 0 || exitTo" class="mb-3 flex min-h-11 items-center gap-2">
      <button
        v-if="!canBack && exitTo"
        type="button"
        :class="[BACK, 'max-lg:hidden']"
        data-testid="quick-close"
        @click="leave"
      >
        <X class="size-5" aria-hidden="true" /> {{ t("common.close") }}
      </button>
      <button
        v-if="canBack"
        type="button"
        :class="BACK"
        data-testid="quick-back"
        @click="emit('back')"
      >
        <ChevronLeft class="size-5 rtl:-scale-x-100" aria-hidden="true" /> {{ t("quick.back") }}
      </button>
      <p v-if="steps > 0" class="ms-auto text-v2-body-sm font-medium tabular-nums text-v2-muted" data-testid="quick-progress">
        {{ stepName ? t("quick.cam.stepOf", { n: step + 1, total: steps, name: stepName }) : t("quick.stepOf", { n: step + 1, total: steps }) }}
      </p>
    </div>

    <p class="hidden text-v2-body-sm font-semibold text-v2-brand-text lg:block">{{ title }}</p>
    <h1 ref="headingEl" tabindex="-1" class="text-xl font-semibold tracking-tight text-foreground text-balance outline-none sm:text-2xl">
      {{ heading }}
    </h1>
    <p v-if="hint" class="mt-1 text-v2-body-sm text-v2-muted">{{ hint }}</p>

    <div class="mt-4 flex-1 space-y-4">
      <slot />
    </div>

    <!-- Pinned above the tab bar (which already pads for the home indicator). -->
    <div
      v-if="$slots.footer"
      class="cam-stickybar sticky -bottom-4 z-10 -mx-4 mt-6 border-t border-border bg-background/95 px-4 py-3 backdrop-blur md:-bottom-6 md:mx-0 md:rounded-t-xl md:px-0 lg:-bottom-8"
      data-testid="quick-footer"
    >
      <slot name="footer" />
    </div>
  </div>
</template>
