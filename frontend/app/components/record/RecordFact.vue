<script setup lang="ts">
import { computed, nextTick, ref, useId } from "vue";
import { Pencil } from "lucide-vue-next";
import type { SelectOption } from "~/components/ui/Select.vue";
import type { FieldSaveResult } from "~/composables/useRecordFieldSave";

/**
 * One fact of a record page, editable where it stands:
 * a click on the value (or Enter on it) opens the field in place; Enter saves (⌘/Ctrl+Enter in a long text), Esc
 * gives up and puts the focus back on the value. A refused save keeps the field open with the server's message.
 * Without `editable` (no permission, a hidden sensitive value) it is a plain label and value.
 */
const props = withDefaults(defineProps<{
  label: string;
  /** What the row shows; the default slot replaces it (e.g. a hidden value). */
  display?: string;
  /** The raw value the field opens with. */
  value?: string | null;
  editable?: boolean;
  type?: "text" | "textarea" | "select" | "date" | "tel";
  options?: SelectOption[];
  required?: boolean;
  /** Saves the typed value ("" = empty): `true` closes the field, `false` keeps it as typed, a string is shown. */
  save?: (value: string) => Promise<FieldSaveResult>;
  rowClass?: string;
  termClass?: string;
  valueClass?: string;
}>(), { display: undefined, value: null, type: "text", options: () => [], save: undefined, rowClass: "", termClass: "", valueClass: "" });

const { t } = useI18n();
const editing = ref(false);
const draft = ref("");
const error = ref("");
const busy = ref(false);
const trigger = ref<HTMLButtonElement | null>(null);
const form = ref<HTMLFormElement | null>(null);
const canEdit = computed(() => props.editable && !!props.save);
const errorId = useId();

async function open() {
  if (!canEdit.value) return;
  draft.value = props.value ?? "";
  error.value = "";
  editing.value = true;
  await nextTick();
  form.value?.querySelector<HTMLElement>("input, select, textarea")?.focus();
}

async function close(refocus: boolean) {
  editing.value = false;
  error.value = "";
  if (!refocus) return;
  await nextTick();
  trigger.value?.focus();
}

async function submit() {
  if (busy.value || !props.save) return;
  const next = props.type === "select" || props.type === "date" ? draft.value : draft.value.trim();
  if (props.required && !next) return void (error.value = t("ui.record.required"));
  busy.value = true;
  try {
    const result = await props.save(next);
    if (result === true) await close(true);
    else if (typeof result === "string") error.value = result;
  } finally {
    busy.value = false;
  }
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === "Escape") {
    event.preventDefault();
    event.stopPropagation();
    void close(true);
  } else if (event.key === "Enter" && props.type === "textarea" && (event.metaKey || event.ctrlKey)) {
    event.preventDefault();
    void submit();
  }
}
</script>

<template>
  <!-- While open the field takes the whole row under its label, so a narrow column still gives room to type. -->
  <div :class="[rowClass, editing && 'flex-wrap']" class="cam-record-fact" :data-editing="editing || undefined" data-testid="record-fact">
    <dt :class="termClass">{{ label }}</dt>
    <dd :class="[valueClass, editing && 'basis-full']" class="min-w-0 flex-1">
      <form v-if="editing" ref="form" class="space-y-v2-8" data-testid="record-fact-form" @submit.prevent="submit" @keydown="onKeydown">
        <UiSelect v-if="type === 'select'" v-model="draft" :options="options" :aria-label="label" :aria-invalid="!!error || undefined" :aria-describedby="error ? errorId : undefined" />
        <UiTextarea v-else-if="type === 'textarea'" v-model="draft" :rows="3" :aria-label="label" :aria-invalid="!!error || undefined" :aria-describedby="error ? errorId : undefined" />
        <UiInput v-else v-model="draft" :type="type" :aria-label="label" :aria-invalid="!!error || undefined" :aria-describedby="error ? errorId : undefined" />
        <p v-if="error" :id="errorId" role="alert" class="text-v2-body-sm text-v2-problem" data-testid="record-fact-error">{{ error }}</p>
        <div class="flex flex-wrap items-center gap-v2-8">
          <UiButton type="submit" size="sm" :loading="busy" data-testid="record-fact-save">{{ t("common.save") }}</UiButton>
          <UiButton type="button" size="sm" variant="ghost" :disabled="busy" data-testid="record-fact-cancel" @click="close(true)">{{ t("common.cancel") }}</UiButton>
          <span v-if="type === 'textarea'" class="text-v2-caption text-v2-muted">{{ t("ui.record.textareaHint") }}</span>
        </div>
      </form>
      <button
        v-else-if="canEdit"
        ref="trigger"
        type="button"
        class="cam-record-fact-value group relative block w-full rounded-v2-sm pe-v2-16 text-start hover:bg-v2-subtle focus-visible:bg-v2-subtle"
        :aria-label="t('ui.record.editField', { label })"
        data-testid="record-fact-edit"
        @click="open"
      >
        <span class="whitespace-pre-line break-words"><slot>{{ display || "—" }}</slot></span>
        <!-- Out of the flow, in the reserved end padding, so a narrow column keeps its words whole. -->
        <Pencil class="absolute end-0 top-1.5 size-3.5 text-v2-muted opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100" aria-hidden="true" />
      </button>
      <span v-else class="whitespace-pre-line break-words"><slot>{{ display || "—" }}</slot></span>
    </dd>
  </div>
</template>
