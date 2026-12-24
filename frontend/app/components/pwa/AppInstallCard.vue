<script setup lang="ts">
import { Download, PanelTop, Share, SquarePlus, X } from "lucide-vue-next";

/**
 * "Install the app" offer: the browser's own install dialog where there is one (Android,
 * desktop Chrome/Edge), two illustrated steps on iPhone/iPad and in Safari on a Mac, nothing once installed.
 * `dismissible` cards ("Not now") stay away for 30 days; the account page keeps it permanent.
 */
const props = withDefaults(defineProps<{ dismissible?: boolean }>(), { dismissible: true });

const { t } = useI18n();
const toast = useToast();
const installer = useInstallPrompt();
const installing = ref(false);

const visible = computed(() => installer.mode.value !== "none" && !(props.dismissible && installer.dismissed.value));

const computer = computed(() => installer.isDesktop.value);
const title = computed(() => (computer.value ? t("pwa.install.desktopTitle") : t("pwa.install.title")));
const text = computed(() => {
  if (installer.mode.value === "ios") return t("pwa.install.iosText");
  if (installer.mode.value === "mac-safari") return t("pwa.install.macText");
  return computer.value ? t("pwa.install.desktopText") : t("pwa.install.text");
});
const steps = computed(() =>
  installer.mode.value === "mac-safari"
    ? [{ icon: PanelTop, text: t("pwa.install.macStep1") }, { icon: SquarePlus, text: t("pwa.install.macStep2") }]
    : [{ icon: Share, text: t("pwa.install.iosStep1") }, { icon: SquarePlus, text: t("pwa.install.iosStep2") }],
);

async function install() {
  installing.value = true;
  try {
    if (await installer.install()) toast.success(computer.value ? t("pwa.install.desktopInstalled") : t("pwa.install.installed"));
  } finally {
    installing.value = false;
  }
}

onMounted(installer.detect);
</script>

<template>
  <UiCard v-if="visible" class="relative overflow-hidden p-4 sm:p-5" data-testid="app-install-card">
    <div class="flex items-start gap-3 pe-8">
      <img src="/icons/icon-192.png" alt="" width="44" height="44" class="size-11 shrink-0 rounded-xl shadow-sm" />
      <div class="min-w-0">
        <h2 class="font-semibold leading-snug">{{ title }}</h2>
        <p class="mt-0.5 text-sm text-slate-600">{{ text }}</p>
      </div>
    </div>

    <UiIconButton
      v-if="dismissible"
      :label="t('pwa.install.notNow')"
      size="sm"
      class="absolute end-2 top-2"
      data-testid="app-install-dismiss"
      @click="installer.dismiss"
    >
      <X class="size-4" aria-hidden="true" />
    </UiIconButton>

    <UiButton
      v-if="installer.mode.value === 'prompt'"
      class="mt-4 w-full sm:w-auto"
      :loading="installing"
      data-testid="app-install-button"
      @click="install"
    >
      <Download class="size-4" aria-hidden="true" /> {{ t("pwa.install.button") }}
    </UiButton>

    <ol v-else class="mt-4 space-y-2" data-testid="app-install-steps">
      <li v-for="(step, index) in steps" :key="step.text" class="flex items-center gap-3 rounded-xl bg-primary-50/70 px-3 py-2.5 text-sm">
        <span class="grid size-9 shrink-0 place-items-center rounded-lg bg-white text-primary-600 shadow-sm">
          <component :is="step.icon" class="size-5" aria-hidden="true" />
        </span>
        <span><strong class="me-1 text-primary-700">{{ index + 1 }}.</strong>{{ step.text }}</span>
      </li>
    </ol>
  </UiCard>
</template>
