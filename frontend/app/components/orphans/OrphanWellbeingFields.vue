<script setup lang="ts">
import { computed } from "vue";
import type { WellbeingArea } from "~/types/orphanWorkflow";
import { WELLBEING_AREAS, WELLBEING_LEVELS } from "~/utils/orphanVisits";
import OrphanChoiceChips from "~/components/orphans/OrphanChoiceChips.vue";

// The optional wellbeing form of a visit: six areas, 1 (serious) … 4 (good). It never touches the priority score —
// the form says so plainly; a 1 opens an urgent task on the server.
const scores = defineModel<Record<WellbeingArea, number | null>>("scores", { required: true });
const note = defineModel<string>("note", { required: true });
defineProps<{ error?: string }>();

const { t } = useI18n();
const levels = computed(() => WELLBEING_LEVELS.map((level) => ({ value: String(level), label: t(`orphans.wellbeing.levels.${level}`) })));

function set(area: WellbeingArea, value: string) {
  scores.value = { ...scores.value, [area]: value ? Number(value) : null };
}
</script>

<template>
  <div class="space-y-v2-16" data-testid="wellbeing-fields">
    <p class="rounded-v2-md bg-v2-subtle px-v2-12 py-v2-8 text-v2-body-sm" role="note" data-testid="wellbeing-score-note">{{ t("orphans.wellbeing.scoreNote") }}</p>
    <p class="text-v2-body-sm text-v2-muted">{{ t("orphans.wellbeing.urgentHint") }}</p>
    <p class="text-v2-body-sm text-v2-muted" data-testid="wellbeing-health-who">{{ t("orphans.wellbeing.healthWho") }}</p>
    <UiFormField v-for="area in WELLBEING_AREAS" :key="area" :label="t(`orphans.wellbeing.areas.${area}`)" required>
      <OrphanChoiceChips :model-value="scores[area] === null ? '' : String(scores[area])" :options="levels" :testid="`wellbeing-${area}`" @update:model-value="set(area, $event)" />
    </UiFormField>
    <p v-if="error" class="text-v2-body-sm text-danger" role="alert">{{ error }}</p>
    <UiFormField :label="t('orphans.wellbeing.note')">
      <UiTextarea v-model="note" :rows="2" />
    </UiFormField>
  </div>
</template>
