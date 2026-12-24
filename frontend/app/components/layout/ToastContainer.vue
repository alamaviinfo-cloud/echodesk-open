<script setup lang="ts">
import { onBeforeUnmount, ref } from "vue";
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from "lucide-vue-next";
import type { Toast } from "~/composables/useToast";
import { useCamLayer } from "~/composables/useCamLayer";

const { t } = useI18n();
const { toasts, remove, pause, resume } = useToast();

const ICONS = { success: CheckCircle2, error: AlertCircle, info: Info, warning: AlertTriangle } as const;
const ICON_COLORS = {
  success: "text-success",
  error: "text-danger",
  info: "text-primary-600",
  warning: "text-warning",
} as const;

// The glass design: dense glass at the bottom centre, risen on the spring, a thin
// countdown line that stops while the pointer or focus is on the toast; an "Open" action is a real link.
const cam = useCamLayer();
// A pause ends on its own: a toast that rises under a resting pointer (or a tap on a phone, which never "leaves") or
// keeps the focus after a click would otherwise stay for minutes. Either hold lasts at most 10 s; then it counts down.
const HOLD_MAX_MS = 10_000;
const hovered = new Set<number>();
const focused = new Set<number>();
const holdCaps = new Map<string, ReturnType<typeof setTimeout>>();
const held = ref<Set<number>>(new Set());
function sync(id: number) {
  const on = hovered.has(id) || focused.has(id);
  const next = new Set(held.value);
  if (on === next.has(id)) return;
  if (on) next.add(id);
  else next.delete(id);
  held.value = next;
  if (on) pause(id);
  else resume(id);
}
/** Keyboard focus (Tab to "Undo") holds for as long as it stays: the undo must not vanish under it. */
function keyboardFocus(event: FocusEvent): boolean {
  try {
    return (event.target as HTMLElement | null)?.matches?.(":focus-visible") ?? false;
  } catch {
    return false;
  }
}
function hold(id: number, by: "hover" | "focus", on: boolean, capped = true) {
  const set = by === "hover" ? hovered : focused;
  if (on === set.has(id)) return;
  if (on) set.add(id);
  else set.delete(id);
  const capKey = `${by}:${id}`;
  clearTimeout(holdCaps.get(capKey));
  holdCaps.delete(capKey);
  if (on && capped) holdCaps.set(capKey, setTimeout(() => hold(id, by, false), HOLD_MAX_MS));
  sync(id);
}
onBeforeUnmount(() => holdCaps.forEach((cap) => clearTimeout(cap)));

async function runAction(toast: Toast) {
  remove(toast.id);
  if (toast.action?.handler) await toast.action.handler();
  else if (toast.action?.to) await navigateTo(toast.action.to);
}
</script>

<template>
  <div
    class="toast-region pointer-events-none fixed inset-x-4 bottom-4 z-[100] flex flex-col items-stretch gap-2 sm:inset-x-auto sm:bottom-5 sm:right-5 sm:w-96"
    :class="cam && 'cam-toasts'"
    role="region"
    :aria-label="t('notifications.title')"
  >
    <TransitionGroup
      :enter-active-class="cam ? 'cam-toast-enter-active' : 'transition duration-200 ease-out'"
      :enter-from-class="cam ? 'cam-toast-enter-from' : 'translate-y-2 opacity-0'"
      :leave-active-class="cam ? 'cam-toast-leave-active' : 'transition duration-150 ease-in'"
      :leave-to-class="cam ? 'cam-toast-leave-to' : 'opacity-0 scale-[0.98]'"
      move-class="transition-transform duration-200"
    >
      <div
        v-for="toast in toasts"
        :key="toast.id"
        :role="toast.type === 'error' ? 'alert' : 'status'"
        :aria-live="toast.type === 'error' ? 'assertive' : 'polite'"
        class="pointer-events-auto flex items-start gap-3 rounded-xl border border-border bg-card p-3.5 shadow-lg shadow-slate-900/10"
        :class="cam && 'cam-glass cam-glass--dense cam-toast'"
        data-testid="toast"
        @mouseenter="hold(toast.id, 'hover', true)"
        @mouseleave="hold(toast.id, 'hover', false)"
        @focusin="hold(toast.id, 'focus', true, !keyboardFocus($event))"
        @focusout="hold(toast.id, 'focus', false)"
      >
        <component :is="ICONS[toast.type]" class="mt-0.5 size-5 shrink-0" :class="ICON_COLORS[toast.type]" aria-hidden="true" />
        <p class="flex-1 text-sm leading-relaxed text-foreground">{{ toast.message }}</p>
        <NuxtLink
          v-if="cam && toast.action?.to"
          :to="toast.action.to"
          class="cam-toast-action shrink-0 px-2 py-1 text-sm font-semibold text-primary-700 hover:bg-primary-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          data-testid="toast-action"
          @click="remove(toast.id)"
        >
          {{ toast.action.label }}
        </NuxtLink>
        <button
          v-else-if="toast.action"
          type="button"
          class="shrink-0 rounded-md px-2 py-1 text-sm font-semibold text-primary-700 hover:bg-primary-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :class="cam && 'cam-toast-action'"
          data-testid="toast-action"
          @click="runAction(toast)"
        >
          {{ toast.action.label }}
        </button>
        <button
          type="button"
          class="-m-1 grid size-8 shrink-0 place-items-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :aria-label="t('common.dismiss')"
          @click="remove(toast.id)"
        >
          <X class="size-4" />
        </button>
        <span
          v-if="cam && toast.duration > 0"
          class="cam-toast-timer"
          :class="held.has(toast.id) && 'cam-toast-timer--held'"
          :style="{ animationDuration: `${toast.duration}ms` }"
          aria-hidden="true"
        />
      </div>
    </TransitionGroup>
  </div>
</template>
