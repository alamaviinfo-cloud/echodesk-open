<script setup lang="ts">
import type { AppNotification } from "~/types";
import {
  formatNotificationTime, notificationAction, notificationActor, notificationIcon, notificationSubject,
} from "~/utils/notifications";

/**
 * One notification: icon, "who did what", the subject and when.
 * Unread rows are tinted with a dot (and say so to screen readers). The bell uses
 * the compact size; `/notifications` the roomy, finger-sized one.
 */
const props = defineProps<{ notification: AppNotification; compact?: boolean; /** The row whose notification is open beside the list. */ current?: boolean }>();
const emit = defineEmits<{ open: [notification: AppNotification] }>();

const { t, locale } = useI18n();

const n = computed(() => props.notification);
const unread = computed(() => !n.value.read_at);
const actor = computed(() => notificationActor(n.value, t));
</script>

<template>
  <button
    type="button"
    data-testid="notification-item"
    :data-unread="unread || undefined"
    :aria-current="current ? 'true' : undefined"
    class="flex w-full items-start text-left transition-colors duration-100 hover:bg-muted focus-visible:bg-muted focus-visible:outline-none active:bg-muted"
    :class="[
      compact ? 'gap-2.5 px-4 py-2.5' : 'min-h-16 gap-3 rounded-xl px-3 py-3',
      unread ? 'bg-primary-50/50' : 'text-slate-600',
    ]"
    @click="emit('open', n)"
  >
    <span
      class="grid shrink-0 place-items-center rounded-full"
      :class="[compact ? 'mt-0.5 size-7' : 'size-10', unread ? 'bg-primary-100 text-primary-700' : 'bg-slate-100 text-slate-500']"
      aria-hidden="true"
    >
      <component :is="notificationIcon(n)" :class="compact ? 'size-3.5' : 'size-[18px]'" />
    </span>
    <span class="min-w-0 flex-1" :class="compact ? 'text-xs' : 'text-sm'">
      <span class="block" :class="unread && !compact ? 'text-foreground' : ''">
        <strong v-if="actor" class="font-semibold">{{ actor }}</strong>
        {{ notificationAction(n, t) }}
      </span>
      <span class="block" :class="[compact ? 'truncate' : 'line-clamp-2', unread ? 'font-semibold text-foreground' : 'font-medium']">
        {{ notificationSubject(n, t, locale) }}
      </span>
      <span class="block text-slate-500" :class="compact ? 'text-[11px]' : 'mt-0.5 text-xs'">{{ formatNotificationTime(n.created_at, t, locale) }}</span>
    </span>
    <template v-if="unread">
      <span class="mt-1.5 size-2 shrink-0 rounded-full bg-primary-500" aria-hidden="true" />
      <span class="sr-only">{{ t("notifications.unread") }}</span>
    </template>
  </button>
</template>
