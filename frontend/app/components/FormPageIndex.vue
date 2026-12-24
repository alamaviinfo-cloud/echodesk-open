<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { AlertCircle, Check } from "lucide-vue-next";
import { revealInForm, scrollBehavior, type IndexEntry } from "~/composables/useFormShell";

/**
 * The long form's index: one line per section with "dolu/toplam", or the number of fields to fix,
 * or a tick when every required field is filled. The section in view is marked (`aria-current="step"`). Beside the
 * form from `lg`, a scrolling row above it on smaller screens.
 */
const props = defineProps<{ entries: IndexEntry[]; draft?: boolean }>();
const { t } = useI18n();
const current = ref<string | null>(null);
// One string: a whitespace-only text node at the start of a `<template v-if>` is dropped by the compiler.
const note = computed(() => (props.draft ? `${t("ui.formPage.indexNote")} ${t("ui.formPage.indexNoteDraft")}` : t("ui.formPage.indexNote")));
// Until the reader scrolls, the first section is the one in view.
const shown = computed(() => current.value ?? props.entries[0]?.id ?? null);

let observer: IntersectionObserver | null = null;
watch(() => props.entries.map((e) => e.el), (els) => {
  observer?.disconnect();
  if (typeof IntersectionObserver === "undefined") return;
  observer = new IntersectionObserver((seen) => {
    for (const entry of seen) {
      if (!entry.isIntersecting) continue;
      const hit = props.entries.find((e) => e.el === entry.target);
      if (hit) current.value = hit.id;
    }
  }, { rootMargin: "-30% 0px -60% 0px" });
  for (const el of els) if (el) observer.observe(el);
}, { immediate: true, flush: "post" });
onBeforeUnmount(() => observer?.disconnect());

function go(entry: IndexEntry) {
  const el = entry.el;
  if (!el) return;
  current.value = entry.id;
  revealInForm(el);
  el.scrollIntoView({ block: "start", behavior: scrollBehavior() });
  const target = el.querySelector<HTMLElement>("[aria-invalid='true']") ?? el.querySelector<HTMLElement>("input:not([type='hidden']), select, textarea");
  target?.focus({ preventScroll: true });
}
</script>

<template>
  <nav :aria-label="t('ui.formPage.index')" class="min-w-0 lg:sticky lg:top-v2-24 lg:self-start" data-testid="form-page-index">
    <ol class="-mx-v2-4 flex gap-v2-4 overflow-x-auto px-v2-4 pb-v2-4 lg:mx-0 lg:grid lg:overflow-visible lg:px-0 lg:pb-0">
      <li v-for="(entry, i) in entries" :key="entry.id" class="shrink-0">
        <button
          type="button"
          class="grid min-h-11 w-full grid-cols-[1.5rem_1fr_auto] items-center gap-v2-8 whitespace-nowrap rounded-v2-md px-v2-12 py-v2-4 text-start text-v2-body-sm font-v2-strong text-v2-muted transition-colors hover:bg-v2-subtle hover:text-v2-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring lg:whitespace-normal"
          :class="{ 'bg-v2-brand-soft text-v2-strong': shown === entry.id }"
          :aria-current="shown === entry.id ? 'step' : undefined"
          data-testid="form-page-index-item"
          @click="go(entry)"
        >
          <span
            class="inline-flex size-6 items-center justify-center rounded-full border text-v2-caption tabular-nums"
            :class="entry.done ? 'border-transparent bg-v2-done-surface text-v2-done' : 'border-v2-border'"
            aria-hidden="true"
          >
            <Check v-if="entry.done" class="size-3.5" />
            <template v-else>{{ i + 1 }}</template>
          </span>
          <span>{{ entry.title }}<span v-if="entry.done" class="sr-only"> ({{ t("ui.formPage.sectionDone") }})</span></span>
          <span v-if="entry.invalid" class="inline-flex items-center gap-1 text-v2-caption text-v2-problem" data-testid="form-page-index-invalid">
            <AlertCircle class="size-3.5" aria-hidden="true" />{{ entry.invalid }}<span class="sr-only"> {{ t("ui.formPage.toFix") }}</span>
          </span>
          <span v-else-if="entry.total" class="hidden text-v2-caption font-v2-regular tabular-nums sm:inline" data-testid="form-page-index-filled">
            {{ entry.filled }}/{{ entry.total }}<span class="sr-only"> {{ t("ui.formPage.filled") }}</span>
          </span>
        </button>
      </li>
    </ol>
    <p class="mt-v2-16 hidden text-v2-caption text-v2-muted lg:block" data-testid="form-page-index-note">{{ note }}</p>
  </nav>
</template>
