<script lang="ts">
import { computed, defineComponent, h, inject, provide, ref, type ComponentPublicInstance, type PropType, type VNode } from "vue";
import { MoreHorizontal } from "lucide-vue-next";
import UiActionSheet from "~/components/ui/ActionSheet.vue";
import UiIconButton from "~/components/ui/IconButton.vue";
import { useMediaQuery } from "~/composables/useMediaQuery";
import { flattenActions, splitActions } from "~/utils/actionBar";
import { mediaBelow } from "~/utils/breakpoints";
import { PREFER_PRIMARY_KEY, PRIMARY_GROUP_KEY, createPrimaryGroup } from "~/utils/camPrimary";

/**
 * Renderless (no DOM): tells the buttons inside an action whether it is the one `primary` prefers, for the glass design's
 * single-primary rule. Every action gets one, so a change of the preferred action never remounts anything.
 */
const ActionSlot = defineComponent({
  name: "UiActionBarSlot",
  props: { preferred: { type: Boolean, default: false } },
  setup(props, { slots }) {
    provide(PREFER_PRIMARY_KEY, computed(() => props.preferred));
    return () => slots.default?.();
  },
});

/**
 * Header actions that collapse on phones (below `md`): the primary action stays,
 * the rest move into a "⋯" bottom sheet where buttons render as list rows. On
 * wider screens the children render exactly as before (`display: contents`),
 * unless `wide-keep` folds the rest there too: then "⋯" opens a menu beside itself, not the sheet.
 *
 *   <UiActionBar primary="edit">
 *     <HistoryButton … />
 *     <UiButton key="edit" …>Edit</UiButton>
 *   </UiActionBar>
 *
 * The sheet keeps its children mounted, so actions that own a dialog (HistoryButton) keep working after the sheet closes.
 */
export default defineComponent({
  name: "UiActionBar",
  props: {
    /** Keys (vnode `key`) of the action that stays on phones, in order of preference; default: the first. */
    primary: { type: [String, Array] as PropType<string | string[]>, default: undefined },
    /** How many actions stay visible on phones. */
    keep: { type: Number, default: 1 },
    /**
     * Glass simplicity: how many actions stay visible on wide screens too; the rest go into the same "⋯"
     * sheet. Unset: every action shows from `md`, as before.
     */
    wideKeep: { type: Number, default: undefined },
    /** Sheet title; defaults to "More actions". */
    title: { type: String, default: undefined },
  },
  setup(props, { slots }) {
    const { t } = useI18n();
    const compact = useMediaQuery(mediaBelow("md"));
    const open = ref(false);
    const sheet = ref<{ hasContent: boolean } | null>(null);
    const moreEl = ref<ComponentPublicInstance | null>(null);
    // A bar outside a PageHeader is its own single-primary group.
    const root = ref<HTMLElement | null>(null);
    if (!inject(PRIMARY_GROUP_KEY, null)) provide(PRIMARY_GROUP_KEY, createPrimaryGroup(root));
    const marked = (nodes: VNode[]) => {
      const preferred = splitActions(nodes, props.primary, 1).visible[0];
      return nodes.map((node) => h(ActionSlot, { key: node.key ?? undefined, preferred: node === preferred }, () => [node]));
    };

    return () => {
      const nodes = marked(flattenActions(slots.default?.() ?? []));
      const folds = compact.value || props.wideKeep !== undefined;
      if (!folds) return h("div", { class: "contents", ref: root }, nodes);

      const { visible, more } = splitActions(nodes, props.primary, compact.value ? props.keep : props.wideKeep);
      const title = props.title ?? t("common.moreActions");
      // Hidden until the sheet reports something pickable (its actions may all hide themselves).
      const showMore = more.length > 0 && !!sheet.value?.hasContent;
      const moreButton = showMore
        ? h(
            UiIconButton,
            { key: "action-bar-more", ref: moreEl, variant: "outline", label: title, "aria-haspopup": "dialog", "aria-expanded": open.value, "data-testid": "action-bar-more", onClick: () => (open.value = true) },
            () => h(MoreHorizontal, { class: "size-5" }),
          )
        : null;
      // Wide screens keep the primary at the row's end; phones keep "⋯" last.
      return h("div", { class: "contents", "data-testid": "action-bar", ref: root }, [
        ...(compact.value ? [...visible, moreButton] : [moreButton, ...visible]),
        more.length
          ? h(UiActionSheet, { key: "action-bar-sheet", ref: sheet, open: open.value, title, list: true, keepMounted: true, anchor: compact.value ? null : ((moreEl.value?.$el as HTMLElement | undefined) ?? null), onClose: () => (open.value = false) }, () => more)
          : null,
      ]);
    };
  },
});
</script>
