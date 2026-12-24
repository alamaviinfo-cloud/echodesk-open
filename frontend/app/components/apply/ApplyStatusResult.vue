<script setup lang="ts">
import { CircleCheck, Hourglass, HeartHandshake } from "lucide-vue-next";
import type { PublicApplicationStatus } from "~/types/applications";
import PublicBrandHeader from "~/components/public/PublicBrandHeader.vue";
import { useCamUi } from "~/composables/useCamUi";
import { STATUS_CAM_CLASS } from "~/utils/statusRing";

// The status of an application in plain, kind words — never anything personal.
const props = defineProps<{ result: PublicApplicationStatus }>();
defineEmits<{ again: [] }>();

const { t } = useI18n();
const fmt = useFormat();

const LOOK = {
  received: { icon: Hourglass, tone: "bg-amber-100 text-amber-700" },
  accepted: { icon: CircleCheck, tone: "bg-emerald-100 text-emerald-700" },
  closed: { icon: HeartHandshake, tone: "bg-slate-100 text-slate-600" },
} as const;
const look = computed(() => LOOK[props.result.status]);
// Classes only; received = quarter (being handled), accepted = full drop, closed = struck.
const cam = useCamUi();
const RING = { received: "active", accepted: "done", closed: "closed" } as const;
const ring = computed(() => RING[props.result.status]);
</script>

<template>
  <UiCard :class="cam ? 'space-y-5 p-v2-24' : 'space-y-5 p-6 text-center'" data-testid="status-result">
    <PublicBrandHeader :name="result.charity_name" :logo-url="result.charity_logo_url" :class="cam ? '!mb-0' : '!mb-0 justify-center'" />
    <UiStatusRing v-if="cam" :family="ring" :class="['cam-public-ring', STATUS_CAM_CLASS[ring]]" />
    <div v-else :class="['mx-auto grid size-16 place-items-center rounded-full', look.tone]" aria-hidden="true">
      <component :is="look.icon" class="size-8" />
    </div>
    <div class="space-y-2">
      <h2 :class="cam ? 'cam-public-title' : 'text-xl font-semibold text-foreground'" data-testid="status-title">{{ t(`apply.status.states.${result.status}.title`) }}</h2>
      <p :class="cam ? 'cam-public-lede' : 'mx-auto max-w-md text-base leading-relaxed text-slate-600'">{{ t(`apply.status.states.${result.status}.body`, { charity: result.charity_name }) }}</p>
      <p class="text-sm text-slate-500">{{ t("apply.status.submittedOn", { date: fmt.date(result.submitted_on) }) }}</p>
    </div>
    <UiButton variant="outline" class="h-12" @click="$emit('again')">{{ t("apply.status.checkAnother") }}</UiButton>
  </UiCard>
</template>
