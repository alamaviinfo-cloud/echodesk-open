<script setup lang="ts">
import { nextTick, onMounted, ref } from "vue";
import type { OrphanDecision } from "~/types/orphanWorkflow";
import { useOrphanDecideForm, type DecideMode } from "~/composables/useOrphanDecideForm";
import OrphanDecideFields from "~/components/orphans/OrphanDecideFields.vue";

/**
 * The decider's form opened in place on the decision card ("solved in place"),
 * the same fields and checks as the window. A decision is never undone: no "Undo" after it.
 */
const props = defineProps<{ decision: OrphanDecision; mode: DecideMode }>();
const emit = defineEmits<{ done: [decision: OrphanDecision]; close: [] }>();

const { t } = useI18n();
const form = useOrphanDecideForm(() => props.decision, () => props.mode, (answer) => emit("done", answer));
const { busy, title, save } = form;
const root = ref<HTMLFormElement | null>(null);
onMounted(() => void nextTick(() => root.value?.focus()));
</script>

<template>
  <form
    ref="root"
    tabindex="-1"
    class="space-y-v2-12 border-t border-v2-border pt-v2-12 focus:outline-none"
    :aria-label="title"
    data-testid="orphan-decide-inline"
    @submit.prevent="save"
    @keydown.esc.stop="emit('close')"
  >
    <p class="text-v2-body font-medium">{{ title }}</p>
    <OrphanDecideFields :form="form" :mode="mode" />
    <div class="flex flex-wrap justify-end gap-v2-8">
      <UiButton type="button" variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton type="submit" :variant="mode === 'decline' ? 'destructive' : 'default'" :loading="busy" data-testid="decide-save">
        {{ t(mode === "sendBack" ? "orphans.decisions.sendBack" : mode === "decline" ? "orphans.decisions.decline" : "common.save") }}
      </UiButton>
    </div>
  </form>
</template>
