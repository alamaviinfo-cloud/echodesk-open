<script setup lang="ts">
import { nextTick, ref } from "vue";
import { Pencil } from "lucide-vue-next";

/**
 * The board's name, renamed in place: the pencil (or a click on the name) turns it into a
 * field; Enter or leaving the field saves, Esc cancels. Without `editable` it is a plain title. The page owns the save
 * and answers whether it worked.
 */
const props = defineProps<{ name: string; editable: boolean; save: (name: string) => Promise<boolean> }>();
const { t } = useI18n();
const editing = ref(false);
const draft = ref("");
const saving = ref(false);
const input = ref<HTMLInputElement | null>(null);

async function start() {
  if (!props.editable) return;
  draft.value = props.name;
  editing.value = true;
  await nextTick();
  input.value?.focus();
  input.value?.select();
}

async function commit() {
  if (!editing.value || saving.value) return;
  const name = draft.value.trim();
  if (!name || name === props.name) {
    editing.value = false;
    return;
  }
  saving.value = true;
  const ok = await props.save(name);
  saving.value = false;
  if (ok) editing.value = false;
}
</script>

<template>
  <div class="flex min-w-0 items-center gap-v2-4">
    <input
      v-if="editing"
      ref="input"
      v-model="draft"
      class="cam-input min-w-0 flex-1 text-v2-title font-v2-strong"
      maxlength="200"
      :aria-label="t('tasks.renameBoard')"
      :disabled="saving"
      data-testid="board-cam-name-input"
      @keydown.enter.prevent="commit"
      @keydown.esc.stop.prevent="editing = false"
      @blur="commit"
    >
    <template v-else>
      <h1 class="cam-page-title min-w-0 truncate" data-testid="board-cam-name" @dblclick="start">{{ name }}</h1>
      <UiIconButton v-if="editable" size="sm" :label="t('tasks.renameBoard')" data-testid="board-cam-rename" @click="start">
        <Pencil class="size-4" />
      </UiIconButton>
    </template>
  </div>
</template>
