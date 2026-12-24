<script setup lang="ts">
import UiCamFigure from "~/components/ui/CamFigure.vue";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch, type Component } from "vue";
import { cn } from "~/utils/cn";
import { useCamUi } from "~/composables/useCamUi";
import { fadeMask, revealTab, revealTabLtr, rovingIndex, stripOverflow } from "~/utils/tabStrip";
import { camSwapIn } from "~/utils/camMotion";

export interface TabItem {
  key: string;
  label: string;
  icon?: Component;
  count?: number | string;
  /** The tab's own address (a tab that is its own page is a link, so it opens in a new tab and copies). */
  to?: string;
}

const props = withDefaults(
  defineProps<{
    modelValue: string;
    tabs: TabItem[];
    variant?: "underline" | "pills";
    /** Used to link tabs to their panels (aria-controls = `${idPrefix}-panel-${key}`). */
    idPrefix?: string;
    /** Tighter padding for long tab bars (8+ tabs) so they fit before they have to scroll. */
    dense?: boolean;
    /** Money tabs: the glass indicator settles on the firm spring, without overshoot. */
    firm?: boolean;
    class?: string;
  }>(),
  { variant: "underline", idPrefix: "tabs", dense: false, firm: false },
);

const emit = defineEmits<{ "update:modelValue": [key: string] }>();

const list = ref<HTMLElement | null>(null);
const indicator = ref({ left: 0, width: 0, ready: false });

function tabEl(key: string) {
  return list.value?.querySelector<HTMLElement>(`[data-tab-key="${CSS.escape(key)}"]`) ?? null;
}

// Hooks from `cam-ui-page.css`, the indicator in both variants, and a strip that measures
// on screen so right-to-left keeps the active tab in view. Flag off: today's classes and left-to-right maths.
const cam = useCamUi();
const rtl = () => !!list.value && getComputedStyle(list.value).direction === "rtl";
// The glass indicator slides only once it stands under the first tab (two frames later), so it never grows in on load.
const camSliding = ref(false);

// The open section may live outside the row ("More" in place): the first tab keeps the row reachable by Tab.
const activeInRow = computed(() => props.tabs.some((tab) => tab.key === props.modelValue));

function syncIndicator(reveal = true) {
  const el = tabEl(props.modelValue);
  // The open section may live outside the row ("More" in place, DetailShell): no underline then.
  if (!el) return void (indicator.value = { ...indicator.value, width: 0 });
  indicator.value = { left: el.offsetLeft, width: el.offsetWidth, ready: true };
  if (cam.value && !camSliding.value) requestAnimationFrame(() => requestAnimationFrame(() => (camSliding.value = true)));
  if (reveal && list.value) (cam.value ? revealTab : revealTabLtr)(list.value, el);
}

// A tab with an address is a plain link: a plain click still moves through v-model (the router), a Ctrl/⌘/middle
// click or "copy link" gets the address.
function onTabClick(event: MouseEvent, key: string, to?: string) {
  if (to && (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0)) return;
  event.preventDefault();
  select(key);
}

function select(key: string) {
  if (key !== props.modelValue) emit("update:modelValue", key);
}

// Roving focus: arrows move between tabs, Home/End jump to the ends.
function onKeydown(event: KeyboardEvent) {
  const keys = props.tabs.map((t) => t.key);
  // Focus sits on the first tab when the open section is outside the row (see `activeInRow`): arrows start there.
  const at = keys.indexOf(props.modelValue);
  const next = rovingIndex(event.key, at < 0 ? 0 : at, keys.length);
  if (next < 0) return;
  event.preventDefault();
  select(keys[next]!);
  void nextTick(() => tabEl(keys[next]!)?.focus());
}

// Edge fades only where tabs are actually hidden, so a strip that fits (or is scrolled
// to the end) doesn't grey out its last tab and the active underline.
const overflow = ref({ start: false, end: false });

function syncOverflow() {
  if (list.value) overflow.value = stripOverflow(list.value, cam.value && rtl());
}

const fade = computed(() => (props.variant === "underline" || cam.value ? overflow.value : { start: false, end: false }));
const fadeStyle = computed(() => fadeMask(fade.value.start, fade.value.end, cam.value && rtl()));

// Tab widths change with the container, late web fonts and label/count updates.
let resizeObserver: ResizeObserver | null = null;

function observeSizes() {
  if (!list.value || typeof ResizeObserver === "undefined") return;
  resizeObserver ??= new ResizeObserver(() => {
    syncIndicator();
    syncOverflow();
  });
  resizeObserver.disconnect();
  resizeObserver.observe(list.value);
  list.value.querySelectorAll<HTMLElement>("[role=tab]").forEach((el) => resizeObserver!.observe(el));
}

onMounted(() => {
  syncIndicator();
  syncOverflow();
  observeSizes();
});
onBeforeUnmount(() => resizeObserver?.disconnect());
watch(() => [props.modelValue, props.tabs.length], () => nextTick(() => syncIndicator()));
// The chosen tab's panel arrives with a 180 ms fade and 6 px from the side of the old tab.
watch(() => props.modelValue, (next, prev) => {
  if (!cam.value || !prev || typeof document === "undefined") return;
  const keys = props.tabs.map((t) => t.key);
  const step = Math.sign(keys.indexOf(next) - keys.indexOf(prev));
  void nextTick(() => camSwapIn(document.getElementById(`${props.idPrefix}-panel-${next}`), rtl() ? -step : step));
});
// The glass look switches after hydration and changes the tab sizes.
watch(cam, () => nextTick(() => {
  syncIndicator();
  syncOverflow();
}));
watch(() => props.tabs.map((tab) => `${tab.key}:${tab.label}:${tab.count ?? ""}`).join("|"), () => nextTick(() => {
  observeSizes();
  syncOverflow();
}));
</script>

<template>
  <div :class="cn('relative', $props.class)">
    <div
      ref="list"
      role="tablist"
      :class="cam
        ? ['relative flex overflow-x-auto cam-tabs', variant === 'pills' ? 'cam-tabs--pills' : 'cam-tabs--underline', dense && 'cam-tabs--dense', firm && 'cam-tabs--firm']
        : ['custom-scrollbar relative flex overflow-x-auto', dense ? 'gap-0.5' : 'gap-1', variant === 'underline' ? 'border-b border-border' : 'rounded-xl bg-muted/70 p-1']"
      :style="fadeStyle"
      :data-fade-start="fade.start || undefined"
      :data-fade-end="fade.end || undefined"
      @keydown="onKeydown"
      @scroll.passive="syncOverflow"
    >
      <component
        :is="tab.to ? 'a' : 'button'"
        v-for="tab in tabs"
        :id="`${idPrefix}-tab-${tab.key}`"
        :key="tab.key"
        :href="tab.to"
        :type="tab.to ? undefined : 'button'"
        role="tab"
        :data-tab-key="tab.key"
        :aria-selected="tab.key === modelValue"
        :aria-controls="`${idPrefix}-panel-${tab.key}`"
        :tabindex="tab.key === modelValue || (!activeInRow && tab.key === tabs[0]?.key) ? 0 : -1"
        :class="cam ? 'cam-tabs-tab relative inline-flex shrink-0 items-center whitespace-nowrap' : cn(
          'relative inline-flex shrink-0 items-center gap-2 whitespace-nowrap text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
          dense ? 'gap-1.5 px-2' : 'px-3',
          variant === 'underline'
            ? 'h-10 rounded-t-md ' + (tab.key === modelValue ? 'text-primary-700' : 'text-muted-foreground hover:text-foreground')
            : 'h-8 rounded-lg ' + (tab.key === modelValue ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'),
        )"
        @click="onTabClick($event, tab.key, tab.to)"
      >
        <component :is="tab.icon" v-if="tab.icon" class="size-4" aria-hidden="true" />
        {{ tab.label }}
        <span
          v-if="tab.count !== undefined && tab.count !== null && tab.count !== ''"
          :class="cam ? 'cam-tabs-count' : ['rounded-full px-1.5 text-xs tabular-nums', tab.key === modelValue ? 'bg-primary-100 text-primary-700' : 'bg-surface-muted text-muted-foreground']"
        ><UiCamFigure v-if="cam && typeof tab.count === 'number'" :value="tab.count" :text="String(tab.count)" roll-only /><template v-else>{{ tab.count }}</template></span>
      </component>
      <span
        v-if="cam"
        aria-hidden="true"
        class="cam-tabs-indicator"
        :data-ready="camSliding || undefined"
        :style="{ '--tab-x': indicator.left, '--tab-w': indicator.width }"
      />
      <span
        v-else-if="variant === 'underline'"
        aria-hidden="true"
        class="pointer-events-none absolute bottom-0 h-0.5 rounded-full bg-primary-600"
        :class="indicator.ready ? 'transition-[transform,width] duration-200 ease-out' : ''"
        :style="{ width: `${indicator.width}px`, transform: `translateX(${indicator.left}px)` }"
      />
    </div>
  </div>
</template>
