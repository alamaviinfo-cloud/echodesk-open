<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { Lock, LockOpen } from "lucide-vue-next";
import { useOrphans } from "~/composables/useOrphans";
import { inOrphanSection, orphanSectionLockedAt } from "~/utils/orphanSectionLock";

// The child files open only after the person confirms it is them on this sign-in (password or 2FA code). Outside the
// section: the page as it is. The server is the gate; this only shows the lock screen, the time left and the button
// that locks it again.
const { t } = useI18n();
// The router's route, not `useRoute()`: in a layout that one follows the rendered page, and a locked section renders
// none, so leaving it (for another module) would never register.
const route = useRouter().currentRoute;
const orphans = useOrphans();
const api = useApi();

const active = computed(() => inOrphanSection(route.value.path));
const until = ref<number | null>(null);
const checked = ref(false);
const modalOpen = ref(false);
const now = ref(Date.now());
const error = ref("");
const busy = ref(false);
let ticker: ReturnType<typeof setInterval> | null = null;

const unlocked = computed(() => until.value !== null && until.value > now.value);
const minutesLeft = computed(() => (until.value ? Math.max(0, Math.ceil((until.value - now.value) / 60000)) : 0));

async function refresh() {
  if (!active.value) return;
  try {
    const status = await orphans.stepUpStatus();
    now.value = Date.now();
    until.value = status.unlocked_until ? Date.parse(status.unlocked_until) : null;
    error.value = "";
  } catch (err) {
    until.value = null;
    error.value = api.resolveError(err);
  } finally {
    checked.value = true;
  }
}

function verified() {
  modalOpen.value = false;
  void refresh();
}

async function lockNow() {
  busy.value = true;
  try {
    await orphans.lockStepUp();
    until.value = null;
  } catch (err) {
    error.value = api.resolveError(err);
  } finally {
    busy.value = false;
  }
}

// Every page of the section refreshes the end (the server slides it with each request).
watch(() => [active.value, route.value.path], () => void refresh(), { immediate: true });
// A 403 from any orphan call: the lock ended (idle, or locked in another tab).
watch(orphanSectionLockedAt, () => {
  until.value = null;
});
// At the shown end, ask the server again: requests since then moved it.
watch(unlocked, (open, wasOpen) => {
  if (wasOpen && !open && until.value !== null) void refresh();
});

// Every minute an unlocked page asks again (the status call never extends the unlock): a lock set in another tab
// or device hides what this one loaded without waiting for its next request.
let ticks = 0;
onMounted(() => {
  ticker = setInterval(() => {
    now.value = Date.now();
    ticks += 1;
    if (ticks % 4 === 0 && unlocked.value) void refresh();
  }, 15000);
});
onBeforeUnmount(() => {
  if (ticker) clearInterval(ticker);
});
</script>

<template>
  <slot v-if="!active" />
  <template v-else-if="unlocked">
    <div class="mb-v2-12 flex items-center justify-end gap-v2-8 text-v2-caption text-v2-muted" data-testid="orphan-section-unlocked">
      <LockOpen class="size-4" aria-hidden="true" />
      <span>{{ t("orphans.sectionLock.left", { minutes: minutesLeft }) }}</span>
      <UiButton size="sm" variant="outline" :loading="busy" data-testid="orphan-section-lock" @click="lockNow">
        <Lock class="size-4" aria-hidden="true" />{{ t("orphans.sectionLock.lock") }}
      </UiButton>
    </div>
    <slot />
  </template>
  <div v-else class="mx-auto flex max-w-md flex-col items-center gap-v2-12 py-v2-48 text-center" data-testid="orphan-section-locked">
    <Lock class="size-10 text-v2-muted" aria-hidden="true" />
    <h1 class="text-v2-title">{{ t("orphans.sectionLock.title") }}</h1>
    <p class="text-v2-body-sm text-v2-muted">{{ t("orphans.sectionLock.intro") }}</p>
    <p v-if="error" class="text-v2-body-sm text-v2-problem" role="alert">{{ error }}</p>
    <UiButton :disabled="!checked" data-testid="orphan-section-open" @click="modalOpen = true">
      {{ t("orphans.sectionLock.open") }}
    </UiButton>
    <OrphanStepUpModal :open="modalOpen" intro-key="orphans.sectionLock.intro" @verified="verified" @close="modalOpen = false" />
  </div>
</template>
