import type { RouteLocationRaw } from "vue-router";

export interface ToastAction {
  label: string;
  /** Runs on click (without the glass design also when `to` is set). With only `to`, the click navigates there. */
  handler?: () => void | Promise<void>;
  /** "Open": the record's address. In the glass design the action is then a real link (new tab, copy address) and `handler` is not run. */
  to?: RouteLocationRaw;
}

export interface Toast {
  id: number;
  message: string;
  type: "success" | "error" | "info" | "warning";
  duration: number;
  action?: ToastAction;
}

interface ToastOptions {
  duration?: number;
  action?: ToastAction;
}

const MAX_VISIBLE = 4;
let nextId = 0;
const timers = new Map<number, { handle: ReturnType<typeof setTimeout> | null; remaining: number; startedAt: number }>();

/**
 * Toast notifications. They auto-dismiss after `duration` (0 = sticky), pause
 * while hovered or focused, and can carry one action such as "Undo".
 */
export function useToast() {
  const toasts = useState<Toast[]>("toasts", () => []);

  function remove(id: number) {
    const timer = timers.get(id);
    if (timer?.handle) clearTimeout(timer.handle);
    timers.delete(id);
    toasts.value = toasts.value.filter((t) => t.id !== id);
  }

  function arm(id: number, ms: number) {
    timers.set(id, { handle: setTimeout(() => remove(id), ms), remaining: ms, startedAt: Date.now() });
  }

  function add(message: string, type: Toast["type"] = "info", options: ToastOptions = {}) {
    const id = nextId++;
    const duration = options.duration ?? (type === "error" ? 6000 : options.action ? 6000 : 4000);
    const next = [...toasts.value, { id, message, type, duration, action: options.action }];
    // Keep the stack short: the oldest toast makes room.
    while (next.length > MAX_VISIBLE) {
      const dropped = next.shift()!;
      const timer = timers.get(dropped.id);
      if (timer?.handle) clearTimeout(timer.handle);
      timers.delete(dropped.id);
    }
    toasts.value = next;
    if (duration > 0) arm(id, duration);
    return id;
  }

  /** Stop the countdown while the user reads or reaches for the action. */
  function pause(id: number) {
    const timer = timers.get(id);
    if (!timer?.handle) return;
    clearTimeout(timer.handle);
    timers.set(id, { handle: null, remaining: Math.max(0, timer.remaining - (Date.now() - timer.startedAt)), startedAt: 0 });
  }

  function resume(id: number) {
    const timer = timers.get(id);
    if (!timer || timer.handle) return;
    arm(id, Math.max(timer.remaining, 1500));
  }

  return {
    toasts,
    success: (msg: string, options?: ToastOptions) => add(msg, "success", options),
    error: (msg: string, options?: ToastOptions) => add(msg, "error", options),
    info: (msg: string, options?: ToastOptions) => add(msg, "info", options),
    warning: (msg: string, options?: ToastOptions) => add(msg, "warning", options),
    remove,
    pause,
    resume,
  };
}
