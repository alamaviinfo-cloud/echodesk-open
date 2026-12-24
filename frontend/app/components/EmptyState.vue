<script setup lang="ts">
import { Inbox, SearchX, type LucideIcon } from "lucide-vue-next";
import { onMounted, ref } from "vue";
import { useHelpUrl } from "~/composables/useHelpUrl";
import { camEmptyArrive } from "~/utils/camMoments";

const props = withDefaults(
  defineProps<{
    title: string;
    description?: string;
    icon?: LucideIcon;
    /**
     * "filtered": the list is empty because of search/filters, not because no
     * records exist — offers "Clear filters" instead of a create action.
     */
    variant?: "default" | "filtered";
    /** Kept for callers: the empty state is never a card any more. */
    bare?: boolean;
    /**
     * A whole list that has no records yet (first use, `UiDataList`): the drop in its echo rings instead of the icon
     * disc, drawn in once per session. Small in-section empties keep the disc.
     */
    illustrated?: boolean;
  }>(),
  { variant: "default", bare: false, illustrated: false },
);

const emit = defineEmits<{ clear: [] }>();
const { t } = useI18n();
const help = useHelpUrl();
// Brand-tinted icon disc and a clearer title, from `cam-ui.css`; flat on the sheet,
// never a card.

// Glass moment: arrives once per session, a filtered one fades. Not over hydrated server
// markup, which is already on screen.
const root = ref<HTMLElement | null>(null);
const hydrating = typeof tryUseNuxtApp === "function" && !!tryUseNuxtApp()?.isHydrating;
onMounted(() => camEmptyArrive(root.value, { key: props.title, filtered: props.variant === "filtered", quiet: hydrating }));
</script>

<template>
  <div ref="root" class="px-6 py-10 text-center" data-testid="empty-state">
    <div v-if="illustrated && variant === 'default'" class="mx-auto mb-3 w-28 cam-empty-icon cam-empty-rings" data-testid="empty-rings">
      <CamStatusRings kind="empty" />
    </div>
    <div v-else class="mx-auto mb-3 grid size-12 place-items-center cam-empty-icon" aria-hidden="true">
      <component :is="icon ?? (props.variant === 'filtered' ? SearchX : Inbox)" class="size-6" />
    </div>
    <p class="cam-empty-title">{{ title }}</p>
    <p v-if="description" class="mx-auto mt-1 max-w-md cam-empty-text">{{ description }}</p>
    <div v-if="variant === 'filtered' || $slots.actions" class="mt-4 flex flex-wrap justify-center gap-2">
      <UiButton v-if="variant === 'filtered'" variant="outline" size="sm" data-testid="empty-clear" @click="emit('clear')">
        {{ t("common.clearFilters") }}
      </UiButton>
      <slot name="actions" />
    </div>
    <a
      v-if="help.enabled && variant === 'default'"
      :href="help.url()"
      target="_blank"
      rel="noopener"
      class="mt-3 inline-flex min-h-[44px] items-center text-sm font-medium text-primary-700 underline-offset-2 hover:underline sm:min-h-0"
      data-testid="empty-help"
    >{{ t("nav.help") }}</a>
  </div>
</template>
