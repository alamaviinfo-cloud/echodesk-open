<script setup lang="ts">
import { useCamStickyBar } from "~/composables/useCamStickyBar";
import { computed, nextTick, provide, ref, useId, watch } from "vue";
import { AlertCircle } from "lucide-vue-next";
import type { RouteLocationRaw } from "vue-router";
import type { LucideIcon } from "lucide-vue-next";
import PageHeader from "~/components/PageHeader.vue";
import type { SaveState } from "~/composables/useAutosave";
import { useUnsavedGuard } from "~/composables/useUnsavedGuard";
import { useConfirm } from "~/composables/useConfirm";
import { FORM_SHELL, createFormShell } from "~/composables/useFormShell";
import { useFormPageDraft } from "~/composables/useFormPageDraft";
import FormPageIndex from "~/components/FormPageIndex.vue";
import FormPageDraftOffer from "~/components/FormPageDraftOffer.vue";

/**
 * A long form as a full page (`/x/new`, `/x/[id]/edit`): `PageHeader` (the one `<h1>`),
 * the form's `UiSection`s, and a sticky action bar with the one primary action, the save status and an optional
 * cancel. Leaving with unsaved changes asks first through the in-app dialog (`useUnsavedGuard` → `useConfirm`;
 * the browser's own prompt on reload). It names the page (`usePageTitle`), so the page does neither. ⌘↵ /
 * Ctrl+↵ anywhere in the form is the primary action (the long-form template).
 *
 * With three or more `UiSection`s an index of the sections stands on the left (filled
 * and invalid count each); the bar says "N fields to fix · Go to the first" while fields show errors, and a submit
 * with errors moves to the first one. With `draftKey` + `draftValue` the form is kept as a draft on this device
 * (offered back on the next visit, removed by `leave()` after a save); leaving then keeps the draft instead of asking.
 */
const props = withDefaults(
  defineProps<{
    title: string;
    description?: string;
    icon?: LucideIcon;
    backTo?: string;
    backLabel?: string;
    /** Text of the one primary action. */
    submitLabel: string;
    /** Something is unsaved: leaving asks first (also while a save runs). After a save leave with `leave(to)`. */
    dirty?: boolean;
    /** Saving is running: the primary action waits. */
    busy?: boolean;
    /** Autosave state shown beside the actions (`UiSaveStatus`). */
    saveState?: SaveState;
    /** Where "Cancel" goes (the guard still asks when dirty); no cancel without it. */
    cancelTo?: string;
    /** The primary action is not possible yet (e.g. a required field is empty). */
    disabled?: boolean;
    /** Keep a draft on this device under this name (per person and organization). Needs `draftValue`. */
    draftKey?: string;
    /** The form's state to keep as the draft; `restoreDraft` gives it back. */
    draftValue?: unknown;
  }>(),
  {
    description: "", icon: undefined, backTo: undefined, backLabel: undefined, dirty: false, busy: false,
    saveState: undefined, cancelTo: undefined, disabled: false, draftKey: undefined, draftValue: undefined,
  },
);

const emit = defineEmits<{ submit: []; retry: []; restoreDraft: [value: unknown] }>();

const { t } = useI18n();
const toast = props.draftKey ? useToast() : null;
const dialog = useConfirm();
const format = useFormat();
const form = createFormShell();
provide(FORM_SHELL, form.shell);
const hasIndex = computed(() => form.entries.value.length >= 3);
const draft = useFormPageDraft({
  key: () => props.draftKey,
  value: () => props.draftValue,
  dirty: () => props.dirty,
  restore: (value) => {
    emit("restoreDraft", value);
    void nextTick(form.touch);
  },
});
// Values changed by code (a picker, a restored draft) fire no input event: count again after each change.
watch(() => JSON.stringify(props.draftValue ?? null), () => void nextTick(form.touch));
// An opaque bar that stops above the phone tab bar.
const stickyBar = useCamStickyBar();
const formId = useId();
usePageTitle(computed(() => props.title));
// A save that just finished leaves through `leave()`: the parent's `dirty = false` reaches this prop only on its
// next render, which may come after the route guard has run.
const released = ref(false);
watch(() => props.dirty, (dirty) => {
  if (dirty) released.value = false;
});
// A form whose draft is kept on the device loses nothing by leaving: no question then.
const draftKept = () => draft.enabled() && !draft.offered.value;
useUnsavedGuard(() => props.dirty && !released.value && !draftKept());

/** Leave without the unsaved-changes question (after a successful save); the draft is done with. */
async function leave(to: RouteLocationRaw) {
  released.value = true;
  draft.discard();
  await navigateTo(to);
}

defineExpose({ leave, focusFirstInvalid: form.focusFirstInvalid });

async function cancel() {
  if (!props.cancelTo) return;
  if (props.dirty && draftKept()) {
    draft.flush();
    const choice = await dialog.choose({
      title: t("ui.formPage.leaveTitle"),
      message: t("ui.formPage.leaveMessage"),
      choices: [{ value: "keep", label: t("ui.formPage.keepDraft") }, { value: "drop", label: t("ui.formPage.dropDraft"), danger: true }],
      cancelText: t("ui.formPage.stay"),
    });
    if (!choice) return;
    if (choice === "drop") draft.discard();
    released.value = true;
  }
  void navigateTo(props.cancelTo);
}

function discardDraft() {
  const dropped = draft.discard();
  if (dropped) toast?.info(t("ui.formPage.draftDropped"), { action: { label: t("common.undo"), handler: () => draft.undoDiscard(dropped) } });
}

async function submit() {
  if (props.busy || props.disabled) return;
  emit("submit");
  // A page sets its errors as it checks: once they are drawn, the cursor goes to the first one.
  await nextTick();
  await nextTick();
  form.touch();
  if (form.invalid.value.length && !document.activeElement?.closest("[aria-invalid='true']")) form.focusFirstInvalid();
}

function onKeydown(event: KeyboardEvent) {
  if (event.key !== "Enter" || !(event.metaKey || event.ctrlKey) || event.isComposing) return;
  event.preventDefault();
  submit();
}
</script>

<template>
  <div class="mx-auto w-full" :class="hasIndex ? 'max-w-6xl' : 'max-w-3xl'" data-testid="form-page">
    <PageHeader :title="title" :description="description || undefined" :icon="icon" :back-to="backTo" :back-label="backLabel" />
    <FormPageDraftOffer v-if="draft.offered.value" :at="draft.offered.value.at" @resume="draft.resume" @discard="discardDraft" />
    <div :class="hasIndex ? 'lg:grid lg:grid-cols-[14rem_minmax(0,48rem)] lg:justify-center lg:gap-v2-32' : ''">
      <FormPageIndex v-if="hasIndex" class="mb-v2-16 lg:mb-0" :entries="form.entries.value" :draft="!!draftKey" />
      <div class="min-w-0">
        <form :id="formId" class="space-y-v2-24 pb-v2-24" novalidate @submit.prevent="submit" @keydown="onKeydown" @input="form.touch" @change="form.touch">
          <slot />
        </form>
        <!-- <main> keeps 2rem of bottom padding at every width; sticky offsets start inside it, so -bottom-8 = its edge. -->
        <div
          role="group"
          :aria-label="t('ui.formPage.actions')"
          :class="stickyBar" class="sticky -bottom-8 z-10 -mx-v2-16 flex flex-wrap items-center justify-end gap-v2-8 border-t border-v2-border bg-v2-surface px-v2-16 py-v2-12 pb-safe-3"
          data-testid="form-page-actions"
        >
          <div class="me-auto flex w-full min-w-0 flex-wrap items-center gap-x-v2-12 gap-y-v2-4 empty:hidden sm:w-auto">
            <UiSaveStatus v-if="saveState" :state="saveState" @retry="emit('retry')" />
            <p v-else-if="draft.savedAt.value" class="text-v2-caption text-v2-muted" data-testid="form-page-draft-saved">
              {{ t("ui.formPage.draftSaved", { time: format.time(draft.savedAt.value) }) }}
            </p>
            <p v-if="form.invalid.value.length" class="inline-flex items-center gap-1 text-v2-body-sm font-v2-strong text-v2-problem" role="status" data-testid="form-page-invalid">
              <AlertCircle class="size-4" aria-hidden="true" />{{ t("ui.formPage.toFixCount", { n: form.invalid.value.length }, form.invalid.value.length) }} ·
              <button type="button" class="underline underline-offset-2" data-testid="form-page-first-invalid" @click="form.focusFirstInvalid()">{{ t("ui.formPage.goFirst") }}</button>
            </p>
          </div>
          <slot name="secondary" />
          <UiButton v-if="cancelTo" variant="ghost" data-testid="form-page-cancel" @click="cancel">
            {{ t("common.cancel") }}
          </UiButton>
          <UiButton type="submit" :form="formId" :loading="busy" :disabled="disabled" data-testid="form-page-submit">
            {{ submitLabel }}
          </UiButton>
        </div>
      </div>
    </div>
  </div>
</template>
