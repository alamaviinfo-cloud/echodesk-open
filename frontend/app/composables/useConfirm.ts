import { ref } from "vue";

export interface ConfirmOptions {
  message: string;
  title?: string;
  confirmText?: string;
  cancelText?: string;
  /** Destructive action: red confirm button. */
  danger?: boolean;
  /**
   * The record the action applies to, so the button reads "<verb> <subject>" (e.g.
   * "Delete “June list”") instead of a bare "OK". Without the glass design the button keeps `confirmText` as before.
   */
  subject?: string;
  /** The button's verb in the glass design; defaults to `confirmText`. */
  verb?: string;
}

export interface PromptOptions extends ConfirmOptions {
  defaultValue?: string;
  placeholder?: string;
  inputLabel?: string;
  inputType?: "text" | "number" | "url" | "email";
  /** Reject empty input (the confirm button stays disabled). */
  required?: boolean;
  /** The input's maxlength (the server's limit, so longer text is never typed and then refused). */
  maxLength?: number;
}

export interface ChoiceOption {
  value: string;
  label: string;
  description?: string;
  danger?: boolean;
}

export interface ChoiceOptions {
  message: string;
  title?: string;
  choices: ChoiceOption[];
  cancelText?: string;
}

export type ConfirmRequest =
  | { id: number; kind: "confirm"; options: ConfirmOptions; resolve: (value: boolean) => void }
  | { id: number; kind: "prompt"; options: PromptOptions; resolve: (value: string | null) => void }
  | { id: number; kind: "choice"; options: ChoiceOptions; resolve: (value: string | null) => void };

const queue = ref<ConfirmRequest[]>([]);
let nextId = 0;

/**
 * In-app replacement for window.confirm/prompt. <UiConfirmHost/> (mounted once
 * in app.vue) renders the first queued request; each call resolves when the
 * user answers, so callers simply `if (!(await confirm(...))) return;`.
 */
export function useConfirm() {
  function confirm(options: ConfirmOptions | string): Promise<boolean> {
    const opts = typeof options === "string" ? { message: options } : options;
    return new Promise((resolve) => {
      queue.value = [...queue.value, { id: ++nextId, kind: "confirm", options: opts, resolve }];
    });
  }

  function prompt(options: PromptOptions): Promise<string | null> {
    return new Promise((resolve) => {
      queue.value = [...queue.value, { id: ++nextId, kind: "prompt", options, resolve }];
    });
  }

  /** Several explicit outcomes (e.g. "Convert" / "Relabel only"); null when cancelled. */
  function choose(options: ChoiceOptions): Promise<string | null> {
    return new Promise((resolve) => {
      queue.value = [...queue.value, { id: ++nextId, kind: "choice", options, resolve }];
    });
  }

  function settle(id: number, value: boolean | string | null) {
    const request = queue.value.find((r) => r.id === id);
    if (!request) return;
    queue.value = queue.value.filter((r) => r.id !== id);
    (request.resolve as (v: typeof value) => void)(value);
  }

  /** Answers every open request with "no" (a confirm → false, a prompt or choice → null). */
  function cancelAll() {
    cancelUpTo(Number.POSITIVE_INFINITY);
  }

  /** Answers "no" to the open requests asked up to `id` (`newestId()` at that moment); later ones stay. */
  function cancelUpTo(id: number) {
    const open = queue.value.filter((request) => request.id <= id);
    if (!open.length) return;
    queue.value = queue.value.filter((request) => request.id > id);
    for (const request of open) (request.resolve as (v: false | null) => void)(request.kind === "confirm" ? false : null);
  }

  /** The id of the newest request asked so far (0 before any). */
  function newestId(): number {
    return nextId;
  }

  return { confirm, prompt, choose, settle, cancelAll, cancelUpTo, newestId, queue };
}
