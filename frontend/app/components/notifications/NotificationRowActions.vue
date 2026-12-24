<script setup lang="ts">
import { computed } from "vue";
import { ArrowRight, Check, CheckCheck } from "lucide-vue-next";
import type { AppNotification } from "~/types";
import { canCompleteFrom, openVerb, type useNotificationRowActions } from "~/composables/useNotificationRowActions";

/**
 * The actions under a notification row: complete for a task given to you or coming due (then "done, undo" in its
 * place), a verb that opens the record, and mark as read while unread. Under the row, never inside its button.
 */
const props = defineProps<{
  notification: AppNotification;
  actions: ReturnType<typeof useNotificationRowActions>;
  /** The bell opens the record from the row itself, so it leaves the open verb out. */
  withOpen?: boolean;
  compact?: boolean;
}>();
const emit = defineEmits<{ read: [notification: AppNotification] }>();
const { t } = useI18n();
const router = useRouter();

const n = computed(() => props.notification);
const done = computed(() => props.actions.done.has(n.value.id));
const busy = computed(() => props.actions.busy.has(n.value.id));
const target = computed(() => (props.withOpen ? props.actions.target(n.value) : null));
const completable = computed(() => canCompleteFrom(n.value));
const shown = computed(() => done.value || completable.value || !!target.value || !n.value.read_at);

function go() {
  if (!target.value) return;
  void router.push(target.value);
}

async function complete() {
  await props.actions.complete(n.value);
  if (props.actions.done.has(n.value.id)) emit("read", n.value);
}
</script>

<template>
  <div v-if="shown" class="cam-row-actions flex flex-wrap items-center gap-v2-8" :class="compact ? 'cam-row-actions--compact' : ''" data-testid="notification-row-actions">
    <p v-if="done" class="flex items-center gap-v2-4 text-v2-body-sm text-v2-muted" role="status" data-testid="notification-task-done">
      <Check class="size-4 text-v2-done" aria-hidden="true" /> {{ t("notifications.cam.taskDone") }}
      <UiButton variant="link" size="sm" :loading="busy" data-testid="notification-task-undo" @click="actions.undo(n)">{{ t("common.undo") }}</UiButton>
    </p>
    <UiButton v-else-if="completable" size="sm" :loading="busy" data-testid="notification-task-complete" @click="complete">
      <Check class="size-4" aria-hidden="true" /> {{ t("notifications.cam.complete") }}
    </UiButton>
    <UiButton v-if="target" variant="outline" size="sm" data-testid="notification-row-open" @click="go">
      {{ t(`notifications.cam.openVerb.${openVerb(n)}`) }} <ArrowRight class="size-4 rtl:-scale-x-100" aria-hidden="true" />
    </UiButton>
    <UiButton v-if="!n.read_at" variant="ghost" size="sm" data-testid="notification-row-read" @click="emit('read', n)">
      <CheckCheck class="size-4" aria-hidden="true" /> {{ t("notifications.cam.markRead") }}
    </UiButton>
  </div>
</template>
