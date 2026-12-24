<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import { Check, Crosshair, Eraser, HelpCircle, Lock, Pencil, X } from "lucide-vue-next";
import type { PhotoImportField, PhotoImportGroupKind, PhotoImportIssue, PhotoImportMode, PhotoImportSchemaField } from "~/types/photoImport";
import { boolChoice, choiceLabelKey, fieldLabelKey, fieldPending, fieldUnread, issueKey, splitMulti } from "~/utils/photoImport";
import PhotoImportFieldInput from "~/components/photoImport/PhotoImportFieldInput.vue";

/**
 * One read value: its label, the "not sure" mark until someone confirms, corrects or clears it (an empty one says that
 * it could not be read, and is filled in or left empty), the importer's messages for it, and "Show on the page" (the viewer frames its region). A value the viewer may not see is never
 * shown or sent: it stays on the server as it is. A confirmed or corrected value without errors folds to one
 * line ("Edit" opens it again; focus moves there when the fold took the focused button away).
 */
const props = defineProps<{
  mode: PhotoImportMode;
  kind: PhotoImportGroupKind;
  field: PhotoImportField;
  spec: PhotoImportSchemaField | null;
  errors: PhotoImportIssue[];
  warnings: PhotoImportIssue[];
  selected: boolean;
  disabled?: boolean;
}>();
const emit = defineEmits<{ select: []; "update:value": [value: string]; confirm: []; clear: []; remove: [] }>();
const { t, te } = useI18n();

const label = computed(() => {
  const key = fieldLabelKey(props.kind, props.field.key);
  return key && te(key) ? t(key) : props.field.key;
});
const pending = computed(() => fieldPending(props.field));
const unread = computed(() => fieldUnread(props.field));
const resolved = computed(() => props.field.unsure && !pending.value);
// The server repeats "confirm this" until the draft is saved; once the person has done it here, it is settled.
// An unread field says it in its own sentence.
const settled = (issue: PhotoImportIssue) => (resolved.value || unread.value) && issue.code === "unsure_unconfirmed";
const openErrors = computed(() => props.errors.filter((issue) => !settled(issue)));
const openWarnings = computed(() => props.warnings.filter((issue) => !settled(issue)));
const issueText = (issue: PhotoImportIssue) => t(issueKey(props.mode, issue.code), { code: issue.code });
const errorText = computed(() => openErrors.value.map(issueText).join(" "));

const reopened = ref(false);
const editButton = ref<{ $el?: HTMLElement } | null>(null);
const folded = computed(() => resolved.value && !reopened.value && !openErrors.value.length && !props.field.hidden);
/** The folded value in the open row's words: choice labels, a list joined, yes/no. Text only, never HTML. */
const shownValue = computed(() => {
  const value = props.field.value.trim();
  if (!value) return "—";
  const choice = (item: string) => {
    const key = choiceLabelKey(props.kind, props.field.key, item);
    return key && te(key) ? t(key) : item;
  };
  const type = props.spec?.type ?? "text";
  if (type === "multi") return splitMulti(value).map(choice).join(", ");
  if (type === "bool") {
    const answer = boolChoice(value);
    return answer ? t(`photoImport.field.${answer}`) : value;
  }
  return type === "choice" ? choice(value) : value;
});
watch(folded, async (now) => {
  if (!now) return;
  await nextTick();
  if (typeof document !== "undefined" && document.activeElement === document.body) editButton.value?.$el?.focus?.();
});
/** A row somebody types in stays open: folded at the first letter, it would take the input away. */
function change(value: string) {
  if (!["choice", "bool"].includes(props.spec?.type ?? "text")) reopened.value = true;
  emit("update:value", value);
}
function reopen() {
  reopened.value = true;
  emit("select");
}
</script>

<template>
  <div
    v-if="folded"
    class="cam-import-fold flex flex-wrap items-center gap-v2-8 rounded-v2-md border border-v2-border px-v2-12 py-v2-8"
    :data-testid="`photo-import-field-${field.key}`"
    data-folded
  >
    <UiStatusBadge family="done" :label="t(field.edited ? 'photoImport.field.corrected' : 'photoImport.field.confirmed')" data-testid="photo-import-resolved" />
    <span v-if="field.sensitive" class="inline-flex items-center gap-v2-4 text-v2-caption text-v2-muted">
      <Lock class="size-3.5" aria-hidden="true" /> {{ t("photoImport.field.sensitive") }}
    </span>
    <span class="text-v2-body-sm text-v2-muted">{{ label }}</span>
    <span class="min-w-0 break-words text-v2-body-sm font-v2-strong text-v2-strong">{{ shownValue }}</span>
    <UiButton ref="editButton" size="sm" variant="ghost" class="ms-auto" :disabled="disabled" data-testid="photo-import-reopen" @click="reopen">
      <Pencil class="size-4" aria-hidden="true" /> {{ t("photoImport.cam.edit") }}
    </UiButton>
  </div>
  <div
    v-else
    class="space-y-v2-8 rounded-v2-md border p-v2-12"
    :class="selected ? 'border-v2-brand bg-v2-brand-soft' : pending ? 'border-v2-waiting-border bg-v2-waiting-surface' : 'border-v2-border'"
    :data-testid="`photo-import-field-${field.key}`"
    @focusin="emit('select')"
  >
    <div class="flex flex-wrap items-center gap-v2-8">
      <UiStatusBadge v-if="pending" family="waiting" :icon="HelpCircle" :label="t('photoImport.field.unsure')" data-testid="photo-import-unsure" />
      <UiStatusBadge v-else-if="resolved" family="done" :label="t(field.edited ? 'photoImport.field.corrected' : 'photoImport.field.confirmed')" data-testid="photo-import-resolved" />
      <span v-if="field.sensitive" class="inline-flex items-center gap-v2-4 text-v2-caption text-v2-muted">
        <Lock class="size-3.5" aria-hidden="true" /> {{ t("photoImport.field.sensitive") }}
      </span>
      <UiIconButton v-if="!field.hidden" class="ms-auto" size="sm" :label="t('photoImport.field.remove', { field: label })" :disabled="disabled" data-testid="photo-import-remove-field" @click="emit('remove')">
        <X class="size-4" aria-hidden="true" />
      </UiIconButton>
    </div>

    <UiFormField :label="label" :error="errorText || undefined">
      <p v-if="field.hidden && field.unread" class="text-v2-body-sm text-v2-muted">—</p>
      <p v-else-if="field.hidden" class="text-v2-body-sm text-v2-muted" data-testid="photo-import-hidden">{{ t("photoImport.field.hidden") }}</p>
      <PhotoImportFieldInput v-else :kind="kind" :spec="spec" :value="field.value" :disabled="disabled" @update:value="change" />
    </UiFormField>
    <p v-if="unread" class="text-v2-body-sm text-v2-waiting" data-testid="photo-import-unread">{{ t(field.hidden ? "photoImport.field.unreadHidden" : "photoImport.field.unread") }}</p>

    <ul v-if="openWarnings.length" class="space-y-v2-4 text-v2-caption text-v2-waiting">
      <li v-for="(issue, i) in openWarnings" :key="i">{{ issueText(issue) }}</li>
    </ul>

    <div v-if="!field.hidden || unread" class="flex flex-wrap items-center gap-v2-4">
      <UiButton v-if="pending" size="sm" variant="outline" :disabled="disabled" data-testid="photo-import-confirm" @click="emit('confirm')">
        <Check class="size-4" aria-hidden="true" /> {{ t(unread ? "photoImport.field.leaveEmpty" : "photoImport.field.confirm") }}
      </UiButton>
      <UiButton v-if="field.value" size="sm" variant="ghost" :disabled="disabled" data-testid="photo-import-clear" @click="emit('clear')">
        <Eraser class="size-4" aria-hidden="true" /> {{ t("photoImport.field.clear") }}
      </UiButton>
      <UiButton size="sm" variant="ghost" data-testid="photo-import-show" @click="emit('select')">
        <Crosshair class="size-4" aria-hidden="true" /> {{ t("photoImport.field.show") }}
      </UiButton>
    </div>
  </div>
</template>
