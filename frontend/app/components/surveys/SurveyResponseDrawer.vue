<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Trash2 } from "lucide-vue-next";
import type { ResponseDetail, SurveyLang, SurveyOut } from "~/types/surveys";
import SurveyAnswerValue from "~/components/surveys/SurveyAnswerValue.vue";
import SurveyResponseLinks from "~/components/surveys/SurveyResponseLinks.vue";
import { useSurveysApi, type ResponseLinkPatch } from "~/composables/useSurveysApi";
import { localized } from "~/utils/surveys/text";

/** One response, shown with its own version's questions; managers fix its links or delete it. */
const props = defineProps<{ survey: SurveyOut; responseId: string | null; canManage: boolean; lang: SurveyLang }>();
const emit = defineEmits<{ close: []; changed: [] }>();
const { t } = useI18n();
const api = useSurveysApi();
const toast = useToast();
const dialog = useConfirm();
const fmt = useFormat();
const detail = ref<ResponseDetail | null>(null);
const failed = ref(false);
const busy = ref(false);
const fallback = computed(() => props.survey.default_language);
const text = (value: Parameters<typeof localized>[0]) => localized(value, props.lang, fallback.value);

async function load() {
  if (!props.responseId) return;
  failed.value = false;
  try {
    detail.value = await api.response(props.survey.id, props.responseId);
  } catch {
    failed.value = true;
  }
}
watch(() => props.responseId, (id) => {
  detail.value = null;
  if (id) void load();
}, { immediate: true });

async function patch(body: ResponseLinkPatch) {
  if (!detail.value) return;
  busy.value = true;
  try {
    detail.value = await api.relink(props.survey.id, detail.value.id, body);
    toast.success(t("surveys.responses.linkSaved"));
    emit("changed");
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}

async function remove() {
  if (!detail.value || !(await dialog.confirm({ message: t("surveys.responses.deleteConfirm"), danger: true, confirmText: t("common.delete") }))) return;
  try {
    await api.removeResponse(props.survey.id, detail.value.id);
    toast.success(t("surveys.responses.deleted"));
    emit("changed");
    emit("close");
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}
</script>

<template>
  <UiDrawer :open="!!responseId" :title="t('surveys.responses.detail')" width-class="sm:w-[34rem]" @close="emit('close')">
    <UiErrorState v-if="failed" compact :message="t('surveys.responses.loadFailed')" @retry="load" />
    <UiSkeletonList v-else-if="!detail" :rows="5" />
    <div v-else class="space-y-5" data-testid="survey-response-detail">
      <dl class="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1 text-sm">
        <dt class="text-muted-foreground">{{ t("surveys.responses.submitted") }}</dt><dd>{{ fmt.dateTime(detail.submitted_at) }}</dd>
        <dt class="text-muted-foreground">{{ t("surveys.filters.channel") }}</dt><dd>{{ t(`surveys.modes.${detail.channel}`) }} · v{{ detail.version_number }} · {{ t(`surveys.langNames.${detail.language}`) }}</dd>
        <template v-if="detail.collector"><dt class="text-muted-foreground">{{ t("surveys.responses.collector") }}</dt><dd>{{ detail.collector.name }}</dd></template>
        <template v-if="detail.respondent"><dt class="text-muted-foreground">{{ t("surveys.responses.respondent") }}</dt><dd>{{ detail.respondent.name }}</dd></template>
        <template v-if="detail.location_label"><dt class="text-muted-foreground">{{ t("surveys.field.location") }}</dt><dd>{{ detail.location_label }}</dd></template>
      </dl>
      <SurveyResponseLinks :response="detail" :can-manage="canManage" :busy="busy" @patch="patch" />
      <section v-for="section in detail.definition.sections" :key="section.key" class="space-y-3">
        <h3 v-if="text(section.title)" class="text-sm font-semibold">{{ text(section.title) }}</h3>
        <div v-for="question in section.questions" :key="question.key" class="space-y-0.5 text-sm">
          <p class="text-muted-foreground">{{ text(question.text) }}</p>
          <SurveyAnswerValue :value="detail.answers[question.key]" :type="question.type" :question="question" :lang="lang" :fallback-lang="fallback" />
        </div>
      </section>
      <UiButton v-if="canManage" variant="outline" class="text-danger" data-testid="survey-response-delete" @click="remove">
        <Trash2 class="size-4" aria-hidden="true" /> {{ t("surveys.responses.delete") }}
      </UiButton>
    </div>
  </UiDrawer>
</template>
