<script setup lang="ts">
import { ref } from "vue";
import { Copy, Lock, Play, Trash2 } from "lucide-vue-next";
import type { SurveyOut } from "~/types/surveys";
import { useSurveysApi, type SurveyAction } from "~/composables/useSurveysApi";
import { anyText, uiSurveyLang } from "~/utils/surveys/text";

/** Open / close, duplicate and delete (in-app confirmations; deleting takes every response and photo with it). */
const props = defineProps<{ survey: SurveyOut }>();
const emit = defineEmits<{ changed: [survey: SurveyOut]; duplicated: [id: string]; deleted: [] }>();
const { t, locale } = useI18n();
const api = useSurveysApi();
const toast = useToast();
const dialog = useConfirm();
const busy = ref<string | null>(null);
// In the glass design the confirm button names the survey ("Close “…”"); without the glass design the subject is not shown.
const subject = () => anyText(props.survey.title, uiSurveyLang(locale.value), props.survey.default_language);

async function run(action: SurveyAction) {
  if (action === "close" && !(await dialog.confirm({ message: t("surveys.actions.closeConfirm"), confirmText: t("surveys.actions.close"), subject: subject() }))) return;
  busy.value = action;
  try {
    const result = await api.act(props.survey.id, action);
    if (action === "duplicate") {
      toast.success(t("surveys.actions.duplicated"));
      emit("duplicated", result.id);
    } else {
      toast.success(t(`surveys.actions.done.${action}`));
      emit("changed", result);
    }
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = null;
  }
}

async function remove() {
  const ok = await dialog.confirm({
    message: t("surveys.actions.deleteConfirm", { n: props.survey.response_count }), danger: true, confirmText: t("common.delete"), subject: subject(),
  });
  if (!ok) return;
  busy.value = "delete";
  try {
    await api.remove(props.survey.id);
    toast.success(t("surveys.actions.deleted"));
    emit("deleted");
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = null;
  }
}
</script>

<template>
  <UiActionBar :primary="survey.status === 'open' ? 'close' : 'open'">
    <UiButton v-if="survey.status !== 'open'" key="open" :loading="busy === 'open'" data-testid="survey-open" @click="run('open')">
      <Play class="size-4" aria-hidden="true" /> {{ t(survey.status === "closed" ? "surveys.actions.reopen" : "surveys.actions.open") }}
    </UiButton>
    <UiButton v-else key="close" variant="outline" :loading="busy === 'close'" data-testid="survey-close" @click="run('close')">
      <Lock class="size-4" aria-hidden="true" /> {{ t("surveys.actions.close") }}
    </UiButton>
    <UiButton key="duplicate" variant="outline" :loading="busy === 'duplicate'" @click="run('duplicate')">
      <Copy class="size-4" aria-hidden="true" /> {{ t("surveys.actions.duplicate") }}
    </UiButton>
    <UiIconButton key="delete" :label="t('surveys.actions.delete')" data-testid="survey-delete" @click="remove"><Trash2 class="size-4" /></UiIconButton>
  </UiActionBar>
</template>
