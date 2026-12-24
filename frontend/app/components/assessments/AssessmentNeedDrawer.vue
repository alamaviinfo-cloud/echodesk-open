<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { NeedKey, NeedsList } from "~/types/assessments";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";

/** The households and people behind one need's count. Names only when the server sent them (`names_hidden` false: roster readers). */
const props = defineProps<{ open: boolean; needKey: NeedKey | null; roundId: string | null }>();
const emit = defineEmits<{ close: [] }>();
const { t } = useI18n();
const assessments = useAssessmentsApi();
const list = ref<NeedsList | null>(null);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");

async function load() {
  if (!props.needKey) return;
  state.value = "loading";
  try {
    list.value = await assessments.needList(props.needKey, { round_id: props.roundId });
    state.value = "ready";
  } catch (err) {
    error.value = assessments.resolveError(err);
    state.value = "error";
  }
}
watch(() => [props.open, props.needKey, props.roundId], () => props.open && void load(), { immediate: true });

const personLabel = (name: string, age: number | null, index: number) =>
  name ? (age !== null ? `${name} (${age})` : name) : t("assessments.needs.personN", { n: index + 1 });
</script>

<template>
  <UiDrawer :open="open" :title="needKey ? t(`assessments.needs.keys.${needKey}.title`) : ''" width-class="sm:w-[560px]" @close="emit('close')">
    <div class="space-y-v2-16 p-v2-16" data-testid="need-drawer">
      <UiSkeletonList v-if="state === 'loading'" :rows="4" />
      <UiErrorState v-else-if="state === 'error'" compact :message="error" @retry="load" />
      <template v-else-if="list">
        <p class="text-sm tabular-nums">{{ t("assessments.needs.listSummary", { households: list.households, people: list.people }) }}</p>
        <p v-if="list.names_hidden" class="text-sm text-v2-muted">{{ t("assessments.needs.namesHidden") }}</p>
        <p v-if="list.links_hidden" class="text-v2-body-sm text-v2-muted" data-testid="need-links-hidden">{{ t("assessments.roster.linksHidden") }}</p>
        <EmptyState v-if="!list.results.length" bare :title="t('assessments.needs.listEmpty')" />
        <ul v-else class="divide-y divide-border rounded-v2-md border border-v2-border">
          <li v-for="row in list.results" :key="row.assessment_id" class="space-y-v2-4 px-v2-12 py-v2-8">
            <p class="flex flex-wrap items-baseline gap-x-v2-8 text-sm">
              <NuxtLink :to="`/assessments/${row.assessment_id}`" class="font-mono font-medium underline-offset-2 hover:underline">{{ row.code }}</NuxtLink>
              <span v-if="row.head_name">{{ row.head_name }}</span>
              <span class="text-v2-muted">{{ [...new Set([row.region, row.community])].filter(Boolean).join(" · ") }}</span>
            </p>
            <ul v-if="row.people.length" class="flex flex-wrap gap-v2-8">
              <li v-for="(person, index) in row.people" :key="person.member_id">
                <span class="text-sm text-v2-muted">{{ personLabel(person.name, person.age, index) }}<template v-if="!person.beneficiary_id && !list.links_hidden"> · {{ t("assessments.needs.unlinked") }}</template></span>
              </li>
            </ul>
          </li>
        </ul>
      </template>
    </div>
  </UiDrawer>
</template>
