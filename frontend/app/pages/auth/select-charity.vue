<script setup lang="ts">
import { Check, ChevronRight, LogOut } from "lucide-vue-next";
import type { Charity, UserPermissions } from "~/types";
import { safeRedirect } from "~/utils/redirect";

definePageMeta({ layout: false, middleware: "auth" });

const { t } = useI18n();
const route = useRoute();
const api = useApi();
const charityState = useCharity();
const mine = useMyCharities();
const toast = useToast();
const signOut = useSignOut();

const charities = ref<Charity[]>([]);
const loading = ref(true);
const loadFailed = ref(false);
const selecting = ref<string | null>(null);
const currentId = computed(() => charityState.current.value?.id ?? null);
const none = computed(() => !loading.value && !loadFailed.value && charities.value.length === 0);
usePageTitle(computed(() => (none.value ? t("charity.noCharities") : t("charity.selectCharity"))));

async function load() {
  loading.value = true;
  loadFailed.value = false;
  try {
    charities.value = await mine.load();
    // One organization needs no choice: the person lands in it.
    if (charities.value.length === 1) {
      await selectCharity(charities.value[0]!);
      return;
    }
  } catch {
    loadFailed.value = true;
  } finally {
    loading.value = false;
  }
}

async function selectCharity(charity: Charity) {
  selecting.value = charity.id;
  try {
    charityState.setCurrent(charity);
    charityState.setPermissions(await api.get<UserPermissions>(`/rbac/charities/${charity.id}/my-permissions`));
    await navigateTo(safeRedirect(route.query.redirect));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    selecting.value = null;
  }
}

onMounted(load);
</script>

<template>
  <div class="flex min-h-dvh flex-col items-center justify-center bg-app-bg p-4 antialiased">
    <div class="absolute right-4 top-4"><AuthLocaleSwitch account /></div>
    <div class="w-full max-w-md">
      <UiCard class="p-6 sm:p-8">
        <div v-if="none" class="text-center" data-testid="no-organization">
          <h1 class="text-xl font-semibold tracking-tight">{{ t("charity.noCharities") }}</h1>
          <p class="mt-2 text-sm text-muted-foreground">{{ t("charity.noCharitiesHint") }}</p>
        </div>
        <div v-else-if="charities.length > 1" class="mb-6 text-center">
          <h1 class="text-xl font-semibold tracking-tight">{{ t("charity.selectCharity") }}</h1>
          <p class="mt-1 text-sm text-muted-foreground">{{ t("charity.selectHint") }}</p>
        </div>

        <UiSkeletonList v-if="loading" :rows="2" />

        <UiErrorState v-else-if="loadFailed" compact @retry="load" />

        <ul v-else-if="!none" class="space-y-2">
          <li v-for="charity in charities" :key="charity.id">
            <button
              type="button"
              class="flex w-full items-center gap-4 rounded-xl border p-4 text-left transition-colors duration-150 hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
              :class="charity.id === currentId ? 'border-primary-300 bg-primary-50/60' : 'border-border'"
              :disabled="!!selecting"
              @click="selectCharity(charity)"
            >
              <img v-if="charity.logo" :src="charity.logo" alt="" class="bg-logo-surface size-10 shrink-0 rounded-lg object-cover" />
              <div v-else class="grid size-10 shrink-0 place-items-center rounded-lg bg-primary-600 font-bold text-white" aria-hidden="true">
                {{ charity.name.charAt(0).toUpperCase() }}
              </div>
              <div class="min-w-0 flex-1">
                <p class="flex flex-wrap items-center gap-2 font-medium">
                  {{ charity.name }}
                  <UiBadge v-if="!charity.is_active" variant="danger" data-testid="charity-paused">{{ t("charity.pausedBadge") }}</UiBadge>
                </p>
                <p v-if="charity.description" class="line-clamp-1 text-sm text-muted-foreground">{{ charity.description }}</p>
              </div>
              <UiSpinner v-if="selecting === charity.id" class="size-4" />
              <span v-else-if="charity.id === currentId" class="inline-flex items-center gap-1 text-xs font-semibold text-primary-700">
                <Check class="size-4" /> {{ t("charity.activeShort") }}
              </span>
              <ChevronRight v-else class="size-5 text-slate-400" aria-hidden="true" />
            </button>
          </li>
        </ul>
      </UiCard>
      <div class="mt-4 flex flex-wrap justify-center gap-2">
        <UiButton variant="ghost" size="sm" @click="signOut">
          <LogOut class="size-4" /> {{ t("auth.logout") }}
        </UiButton>
      </div>
    </div>
  </div>
</template>
