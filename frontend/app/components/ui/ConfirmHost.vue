<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { AlertTriangle } from "lucide-vue-next";
import { useConfirm } from "~/composables/useConfirm";
import { useCamLayer } from "~/composables/useCamLayer";
import { confirmLabel } from "~/utils/confirmLabel";

const { t } = useI18n();
const { queue, settle } = useConfirm();

const current = computed(() => queue.value[0] ?? null);
// The bottom card in dense glass (a prompt keeps the opaque sheet: it is a form) and a
// named button ("Delete “June list”") when the call passes `subject`. Without the glass design this renders as before.
const cam = useCamLayer();
const acceptLabel = computed(() => {
  const request = current.value;
  if (!request || request.kind === "choice") return "";
  // A prompt names its record the same way (a reason asked for one record); without a subject it is unchanged.
  return confirmLabel(request.options, cam.value, t);
});
const input = ref("");

watch(current, (request) => {
  input.value = request?.kind === "prompt" ? request.options.defaultValue ?? "" : "";
});

const canSubmit = computed(() => {
  const request = current.value;
  if (request?.kind !== "prompt") return true;
  return !request.options.required || input.value.trim().length > 0;
});

function cancel() {
  const request = current.value;
  if (!request) return;
  settle(request.id, request.kind === "confirm" ? false : null);
}

function accept() {
  const request = current.value;
  if (!request || !canSubmit.value) return;
  settle(request.id, request.kind === "prompt" ? input.value : true);
}

function pick(value: string) {
  if (current.value) settle(current.value.id, value);
}
</script>

<template>
  <UiModal
    :open="!!current"
    :title="current?.options.title || t('common.areYouSure')"
    size="sm"
    layer="top"
    :guard="false"
    :glass="cam && current?.kind !== 'prompt'"
    @close="cancel"
  >
    <template v-if="current">
      <form class="space-y-4" data-testid="confirm-dialog" @submit.prevent="accept">
        <div class="flex gap-3">
          <div
            v-if="current.kind === 'confirm' && current.options.danger"
            class="grid size-9 shrink-0 place-items-center rounded-full bg-danger-surface text-danger"
            aria-hidden="true"
          >
            <AlertTriangle class="size-4" />
          </div>
          <p class="whitespace-pre-line text-sm leading-relaxed text-foreground">{{ current.options.message }}</p>
        </div>

        <UiFormField v-if="current.kind === 'prompt'" :label="current.options.inputLabel">
          <UiInput
            v-model="input"
            :type="current.options.inputType ?? 'text'"
            :placeholder="current.options.placeholder"
            :maxlength="current.options.maxLength"
            data-autofocus
            data-testid="confirm-input"
          />
        </UiFormField>

        <div v-if="current.kind === 'choice'" class="space-y-2">
          <button
            v-for="choice in current.options.choices"
            :key="choice.value"
            type="button"
            class="w-full rounded-xl border px-4 py-3 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            :class="choice.danger ? 'border-danger-border hover:bg-danger-surface' : 'border-border hover:border-primary-300 hover:bg-primary-50/50'"
            :data-testid="`confirm-choice-${choice.value}`"
            @click="pick(choice.value)"
          >
            <span class="block text-sm font-medium" :class="choice.danger ? 'text-danger' : 'text-foreground'">{{ choice.label }}</span>
            <span v-if="choice.description" class="mt-0.5 block text-xs text-muted-foreground">{{ choice.description }}</span>
          </button>
        </div>

        <div class="flex flex-col-reverse gap-2 pt-1 sm:flex-row sm:justify-end">
          <UiButton
            variant="outline"
            :data-autofocus="current.kind === 'confirm' && current.options.danger ? '' : undefined"
            data-testid="confirm-cancel"
            @click="cancel"
          >
            {{ current.options.cancelText || t("common.confirmCancel") }}
          </UiButton>
          <UiButton
            v-if="current.kind !== 'choice'"
            type="submit"
            :variant="current.kind === 'confirm' && current.options.danger ? 'destructive' : 'default'"
            :disabled="!canSubmit"
            :data-autofocus="current.kind === 'confirm' && !current.options.danger ? '' : undefined"
            data-testid="confirm-accept"
          >
            {{ acceptLabel }}
          </UiButton>
        </div>
      </form>
    </template>
  </UiModal>
</template>
