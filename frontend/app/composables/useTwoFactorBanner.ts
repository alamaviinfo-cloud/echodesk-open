import { computed, ref } from "vue";
import { isClient } from "~/utils/env";

const DISMISS_KEY = "two_factor_banner_dismissed_at";
const DISMISS_DAYS = 30;

/** Bumped on every dismissal, so `visible` reads the device's memory again (localStorage is not reactive). */
const dismissals = ref(0);
/** Who closed it on this page, for when the device refuses to store it (private browsing, quota). */
const closedHere = ref<string | null>(null);

// Per person on the device: one person closing it does not hide it for the next one who signs in here.
function keyFor(userId?: string): string {
  return userId ? `${DISMISS_KEY}:${userId}` : DISMISS_KEY;
}

function readDismissedAt(userId?: string): number {
  if (!isClient) return 0;
  try {
    return Number(localStorage.getItem(keyFor(userId)) || 0);
  } catch {
    return 0;
  }
}

/**
 * Visibility of the 2FA recommendation banner and its dismissal, remembered for 30 days per person on this device.
 * Two-step verification is recommended, never enforced (`two_factor_recommended`), so a dismissal always counts.
 */
export function useTwoFactorBanner() {
  const route = useRoute();
  const { user, ensure } = useCurrentUser();

  function hydrate() {
    void ensure();
  }

  const visible = computed(() => {
    void dismissals.value;
    const person = user.value;
    if (!person?.two_factor_recommended || route.path === "/account") return false;
    if (closedHere.value === keyFor(person.id)) return false;
    return Date.now() - readDismissedAt(person.id) > DISMISS_DAYS * 86_400_000;
  });

  function dismiss() {
    const key = keyFor(user.value?.id);
    closedHere.value = key;
    if (isClient) {
      try {
        localStorage.setItem(key, String(Date.now()));
      } catch {
        // Kept for this page only (closedHere).
      }
    }
    dismissals.value += 1;
  }

  return { visible, hydrate, dismiss };
}
