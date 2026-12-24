import { ref } from "vue";
import { needsStepUp } from "~/utils/orphans";

/**
 * Runs a protected orphan read (identity, a document file, an identity export). When the server asks for the
 * step-up of this sign-in (`error.orphans.step_up_required`), `open` turns on for `OrphanStepUpModal`; after
 * `verified()` the same request runs again, after `cancel()` it answers null. Nothing is kept between runs.
 */
export function useOrphanStepUp() {
  const open = ref(false);
  let waiting: { retry: () => void; giveUp: () => void } | null = null;

  async function run<T>(request: () => Promise<T>): Promise<T | null> {
    try {
      return await request();
    } catch (err) {
      if (!needsStepUp(err)) throw err;
      waiting?.giveUp();
      return new Promise<T | null>((resolve, reject) => {
        waiting = {
          retry: () => request().then(resolve, reject),
          giveUp: () => resolve(null),
        };
        open.value = true;
      });
    }
  }

  function settle(verified: boolean) {
    open.value = false;
    const next = waiting;
    waiting = null;
    if (verified) next?.retry();
    else next?.giveUp();
  }

  return { open, run, verified: () => settle(true), cancel: () => settle(false) };
}
