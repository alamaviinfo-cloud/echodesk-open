<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ListChecks } from "lucide-vue-next";
import type { RecordResponsePage } from "~/types/surveys";
import SurveyAnswerValue from "~/components/surveys/SurveyAnswerValue.vue";
import { useSurveysApi } from "~/composables/useSurveysApi";
import { anyText, localized, uiSurveyLang } from "~/utils/surveys/text";

/** Survey responses filed under a record (a person or a household): the first answers of each. */
const props = defineProps<{ kind: "beneficiary" | "household"; recordId: string }>();
const { t, locale } = useI18n();
const api = useSurveysApi();
const fmt = useFormat();
const LIMIT = 20;
const page = ref<RecordResponsePage | null>(null);
const failed = ref(false);
const lang = computed(() => uiSurveyLang(locale.value));

async function load() {
  failed.value = false;
  try {
    page.value = await api.forRecord({ [`${props.kind}_id`]: props.recordId, offset: 0, limit: LIMIT });
  } catch {
    failed.value = true;
  }
}
watch(() => props.recordId, load, { immediate: true });
</script>

<template>
  <section class="space-y-3" data-testid="record-survey-responses">
    <UiErrorState v-if="failed" compact :message="t('surveys.record.loadFailed')" @retry="load" />
    <UiSkeletonList v-else-if="!page" :rows="3" />
    <EmptyState v-else-if="!page.items.length" bare :icon="ListChecks" :title="t('surveys.record.empty')" />
    <template v-else>
      <ul class="space-y-2">
        <li v-for="item in page.items" :key="item.id" class="relative space-y-1.5 rounded-xl border border-border bg-card px-4 py-3 hover:bg-muted">
          <NuxtLink :to="{ path: `/surveys/${item.survey_id}`, query: { tab: 'responses', response: item.id } }" class="block font-medium after:absolute after:inset-0">
            {{ anyText(item.survey_title, lang, item.default_language) }}
          </NuxtLink>
          <p class="text-xs text-muted-foreground">{{ fmt.dateTime(item.submitted_at) }} · {{ t(`surveys.modes.${item.channel}`) }}<template v-if="item.collector_name"> · {{ item.collector_name }}</template></p>
          <dl class="grid gap-x-3 gap-y-0.5 text-sm sm:grid-cols-[minmax(0,14rem)_minmax(0,1fr)]">
            <template v-for="answer in item.preview" :key="answer.key">
              <dt class="truncate text-muted-foreground">{{ localized(answer.text, lang, item.default_language) }}</dt>
              <dd class="min-w-0"><SurveyAnswerValue :value="answer.value" type="short_text" :question="null" :lang="lang" :fallback-lang="item.default_language" compact /></dd>
            </template>
          </dl>
        </li>
      </ul>
      <p v-if="page.total > page.items.length" class="text-sm text-muted-foreground">{{ t("surveys.record.more", { shown: page.items.length, total: page.total }) }}</p>
    </template>
  </section>
</template>
