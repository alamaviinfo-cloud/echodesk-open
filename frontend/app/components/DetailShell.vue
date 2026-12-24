<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { LucideIcon } from "lucide-vue-next";
import DetailShellFacts, { type DetailFact } from "~/components/DetailShellFacts.vue";
import DetailShellTabs from "~/components/DetailShellTabs.vue";
import PageHeader from "~/components/PageHeader.vue";
import UiActionBar from "~/components/ui/ActionBar.vue";
import type { TabItem } from "~/components/ui/Tabs.vue";
import { useDetailTabs } from "~/composables/useDetailTabs";
import { useStuck } from "~/composables/useStuck";
import type { StatusFamily } from "~/utils/status";

/**
 * A record page: back link + name (the page's one `<h1>` through `PageHeader`) + status +
 * one primary action and "⋯" (`UiActionBar`), an info strip, then at most 4–6 main tabs kept in the URL with an
 * optional "More ▾". It names the page (`usePageTitle`), so the page does neither.
 */
const props = withDefaults(defineProps<{
  title: string;
  description?: string;
  icon?: LucideIcon;
  backTo?: string;
  backLabel?: string;
  status?: { family: StatusFamily; label: string };
  facts?: DetailFact[];
  tabs: TabItem[];
  moreTabs?: TabItem[];
  tabParam?: string;
  primary?: string | string[];
  /** How many actions stay beside "⋯" on wide screens too (`UiActionBar` `wideKeep`); unset, all show from `md`. */
  wideKeep?: number;
  idPrefix?: string;
  /** The record's id: its header echoes when the record was just created (`camAnnounce`). */
  echoId?: string;
  /** A section picked from "More" stays in the menu, which then names it (`useDetailTabs` `inPlace`). */
  moreInPlace?: boolean;
}>(), { moreTabs: () => [], tabParam: "tab", wideKeep: undefined, idPrefix: "detail", moreInPlace: false });

const emit = defineEmits<{ "update:tab": [key: string] }>();

usePageTitle(computed(() => props.title));
const { tab, visible, hidden, choose } = useDetailTabs(() => props.tabs, () => props.moreTabs, props.tabParam, props.moreInPlace);
watch(tab, (key) => emit("update:tab", key));
const showTabs = computed(() => visible.value.length > 1 || hidden.value.length > 0);
// The tab row stays at the top of the sheet while the record scrolls under it; once it sticks it
// names the record, so a long tab never loses whose it is.
const sentinel = ref<HTMLElement | null>(null);
const stuck = useStuck(sentinel);
</script>

<template>
  <div data-testid="detail-shell">
    <PageHeader :title="title" :description="description" :icon="icon" :back-to="backTo" :back-label="backLabel" :data-echo-id="echoId">
      <template v-if="$slots.actions || $slots.menu" #actions>
        <UiActionBar v-if="$slots.actions" :primary="primary" :wide-keep="wideKeep"><slot name="actions" /></UiActionBar>
        <!-- A dropdown (e.g. AiActionsMenu) sits beside the bar, never inside it. -->
        <slot name="menu" />
      </template>
    </PageHeader>
    <slot name="facts">
      <DetailShellFacts v-if="status || facts?.length" :status="status" :facts="facts" />
    </slot>
    <div ref="sentinel" class="h-px" aria-hidden="true" />
    <div
      v-if="showTabs"
      class="cam-record-strip sticky top-0 z-20 -mx-v2-4 flex items-end gap-v2-12 bg-v2-surface px-v2-4"
      :data-stuck="stuck || undefined"
      data-testid="detail-strip"
    >
      <!-- Shown to the eye only: the page's h1 already names the record for a screen reader. From lg the top bar's
           trail names it already (usePageTitleAway), so the strip leaves it there. -->
      <span v-if="stuck" class="mb-v2-12 hidden max-w-xs shrink-0 truncate text-v2-body font-semibold text-v2-strong sm:block lg:hidden" aria-hidden="true" data-testid="detail-strip-name">{{ title }}</span>
      <DetailShellTabs v-model="tab" class="min-w-0 flex-1" :tabs="visible" :more="hidden" :id-prefix="idPrefix" @choose="choose" />
    </div>
    <div
      :id="`${idPrefix}-panel-${tab}`"
      :role="showTabs ? 'tabpanel' : undefined"
      :aria-labelledby="showTabs ? `${idPrefix}-tab-${tab}` : undefined"
      class="mt-v2-16"
      data-testid="detail-panel"
    >
      <slot :name="`tab-${tab}`"><slot :tab="tab" /></slot>
    </div>
  </div>
</template>
