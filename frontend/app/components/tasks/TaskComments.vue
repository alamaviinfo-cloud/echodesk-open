<script setup lang="ts">
import type { TaskDetail } from "~/types";

/** A task's comments, oldest first, with a box to add one. */
const props = defineProps<{ charityId: string; task: TaskDetail }>();
const emit = defineEmits<{ updated: [task: TaskDetail] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const format = useFormat();
const draft = ref("");
const sending = ref(false);

function initials(name: string): string {
  return name.split(" ").filter(Boolean).map((p) => p[0]).join("").slice(0, 2).toLocaleUpperCase() || "?";
}

async function send() {
  const body = draft.value.trim();
  if (!body || sending.value) return;
  sending.value = true;
  try {
    emit("updated", await api.post<TaskDetail>(`/charities/${props.charityId}/tasks/${props.task.id}/comments`, { body }));
    draft.value = "";
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    sending.value = false;
  }
}
</script>

<template>
  <div class="space-y-3" data-testid="task-comments">
    <article v-for="c in task.comments" :key="c.id" class="flex gap-2.5">
      <span class="grid size-7 shrink-0 place-items-center rounded-full bg-primary-100 text-[11px] font-bold text-primary-700" aria-hidden="true">
        {{ initials(c.author_name) }}
      </span>
      <div class="min-w-0">
        <p class="text-xs">
          <span class="font-semibold">{{ c.author_name }}</span>
          <time class="ml-1 text-slate-500" :datetime="c.created_at" :title="format.dateTime(c.created_at)">{{ format.relative(c.created_at) }}</time>
        </p>
        <p class="whitespace-pre-line text-sm" dir="auto">{{ c.body }}</p>
      </div>
    </article>
    <p v-if="!task.comments.length" class="text-xs text-slate-500">{{ t("tasks.noComments") }}</p>
    <form class="flex gap-1.5" @submit.prevent="send">
      <UiTextarea
        v-model="draft"
        :rows="2"
        :placeholder="t('tasks.commentPlaceholder')"
        :aria-label="t('tasks.commentPlaceholder')"
        class="text-sm"
        @keydown.enter.ctrl.prevent="send"
        @keydown.enter.meta.prevent="send"
      />
      <UiButton type="submit" size="sm" data-testid="comment-send" :loading="sending" :disabled="!draft.trim()">{{ t("tasks.send") }}</UiButton>
    </form>
  </div>
</template>
