<script setup lang="ts">
import { CircleAlert } from "lucide-vue-next";
import { statusPageKind } from "~/utils/statusPage";
import { camDraw } from "~/utils/camMoments";
import { useLocaleDir } from "~/composables/useLocaleDir";
import { useBrand } from "~/composables/useBrand";

/**
 * The glass design's status page: one sheet on the light field with the reason in a plain sentence,
 * "Back to home" first, and "Try again" for an error. A missing page and a closed one draw the echo rings; a missing page also offers a page search and "Were you looking for" (`CamNotFoundHelp`).
 * Rendered by `app/error.vue`; it reads no flag, and the organization only through the pages it may offer.
 */
const props = defineProps<{ statusCode?: number | string; home: () => void; go?: (to: string) => void }>();
const { t, locale } = useI18n();
const dir = useLocaleDir();
const { name: productName } = useBrand();

const kind = computed(() => statusPageKind(props.statusCode));
const rings = computed(() => (kind.value === "notFound" || kind.value === "forbidden" ? kind.value : null));
const reload = () => window.location.reload();

const picture = ref<HTMLElement | null>(null);
onMounted(() => camDraw(picture.value?.querySelector("svg"), 600));
</script>

<template>
  <div class="cam-status cam-field" :lang="locale" :dir="dir" data-testid="cam-status">
    <main class="cam-status-sheet" :data-kind="kind">
      <span v-if="rings" ref="picture" class="cam-status-rings"><CamStatusRings :kind="rings" /></span>
      <span v-else class="cam-status-icon" aria-hidden="true"><CircleAlert class="size-6" /></span>
      <h1 class="text-v2-title font-semibold text-v2-strong">{{ t(`ui.cam.status.${kind}.title`) }}</h1>
      <p class="text-v2-body text-v2-muted">{{ t(`ui.cam.status.${kind}.body`) }}</p>
      <CamNotFoundHelp v-if="kind === 'notFound' && go" :go="go" />
      <div class="cam-status-actions">
        <UiButton data-testid="cam-status-home" @click="home">{{ t("ui.cam.status.home") }}</UiButton>
        <UiButton v-if="kind === 'error'" variant="secondary" data-testid="cam-status-retry" @click="reload">{{ t("ui.cam.status.retry") }}</UiButton>
      </div>
      <p v-if="statusCode" class="text-v2-caption text-v2-muted tabular-nums">{{ t("ui.cam.status.code", { code: statusCode }) }}</p>
    </main>
    <p class="cam-status-brand text-v2-caption text-v2-muted">
      <CamLogoMark :size="18" class="text-v2-brand" />
      <span>{{ productName }}</span>
    </p>
  </div>
</template>
