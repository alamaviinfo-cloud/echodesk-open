<script setup lang="ts">
import { useCamStickyBar } from "~/composables/useCamStickyBar";
import { computed, onMounted, provide, reactive, ref, watch } from "vue";
import { Save } from "lucide-vue-next";
import type { SurveyLang, SurveyOut } from "~/types/surveys";
import SurveySettingsLinks from "~/components/surveys/SurveySettingsLinks.vue";
import SurveySettingsModes from "~/components/surveys/SurveySettingsModes.vue";
import { useSurveyPickers } from "~/composables/useSurveyPickers";
import { useSurveysApi } from "~/composables/useSurveysApi";
import { BUILDER_KEY } from "~/utils/surveys/builderContext";
import { formFrom, patchFrom, settingsProblems } from "~/utils/surveys/settings";

/** "Sharing and settings": texts, who answers and how, links, open window and retention; saved together. */
const props = defineProps<{ survey: SurveyOut; canManage: boolean }>();
const emit = defineEmits<{ saved: [survey: SurveyOut] }>();
const { t } = useI18n();
// An opaque bar that stops above the phone tab bar.
const stickyBar = useCamStickyBar();
const api = useSurveysApi();
const toast = useToast();
const dialog = useConfirm();
const pickers = useSurveyPickers();
// Opening and closing times are the organization's clock, whatever zone this device is in.
const orgTime = useOrgTime();

const form = reactive(formFrom(props.survey, orgTime.zone.value));
const snapshot = ref(JSON.stringify(form));
const editLang = ref<SurveyLang>(props.survey.default_language);
const defaultLang = computed(() => props.survey.default_language);
const tried = ref(false);
const saving = ref(false);
const dirty = computed(() => props.canManage && JSON.stringify(form) !== snapshot.value);
const problems = computed(() => (tried.value ? settingsProblems(form, props.survey.default_language) : {}));
useUnsavedGuard(dirty);

provide(BUILDER_KEY, {
  definition: { sections: [] }, editLang, defaultLang, problems: computed(() => ({})),
  serverError: ref(null), readonly: computed(() => !props.canManage),
});

function reset(survey: SurveyOut) {
  Object.assign(form, formFrom(survey, orgTime.zone.value));
  snapshot.value = JSON.stringify(form);
  tried.value = false;
}
watch(() => props.survey.updated_at, () => !dirty.value && reset(props.survey));
onMounted(() => {
  if (!props.canManage) return;
  void pickers.loadPeople();
});

async function save() {
  tried.value = true;
  if (Object.keys(settingsProblems(form, props.survey.default_language)).length) return;
  saving.value = true;
  try {
    const saved = await api.patch(props.survey.id, patchFrom(form, orgTime.zone.value));
    toast.success(t("surveys.settings.saved"));
    emit("saved", saved);
    reset(saved);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}

async function regenerate() {
  const ok = await dialog.confirm({ message: t("surveys.settings.regenerateConfirm"), danger: true, confirmText: t("surveys.settings.regenerate") });
  if (!ok) return;
  try {
    emit("saved", await api.act(props.survey.id, "regenerate-token"));
    toast.success(t("surveys.settings.regenerated"));
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}
</script>

<template>
  <div class="space-y-4" data-testid="survey-settings">
    <div v-if="survey.languages.length > 1" role="group" :aria-label="t('surveys.builder.editLanguage')" class="inline-flex rounded-lg border border-border bg-card p-0.5">
      <button
        v-for="code in survey.languages" :key="code" type="button" class="min-h-9 rounded-md px-3 text-sm font-medium"
        :class="editLang === code ? 'bg-primary text-primary-foreground' : 'hover:bg-muted'" :aria-pressed="editLang === code" @click="editLang = code"
      >
        {{ t("surveys.builder.editIn", { language: t(`surveys.langNames.${code}`) }) }}
      </button>
    </div>
    <fieldset :disabled="!canManage" class="grid min-w-0 items-start gap-4 lg:grid-cols-2">
      <SurveySettingsModes :form="form" :survey="survey" :roles="pickers.roles.value" :teams="pickers.teams.value" :members="pickers.members.value" :can-manage="canManage" @regenerate="regenerate" />
      <SurveySettingsLinks :form="form" :problems="problems" />
    </fieldset>
    <div v-if="canManage" :class="stickyBar" class="sticky -bottom-4 z-10 flex items-center justify-end gap-2 border-t border-border bg-background/95 py-3 backdrop-blur md:-bottom-6 lg:-bottom-8">
      <span v-if="dirty" class="me-auto text-sm text-muted-foreground">{{ t("surveys.builder.unsaved") }}</span>
      <UiButton :loading="saving" :disabled="!dirty" data-testid="survey-settings-save" @click="save"><Save class="size-4" aria-hidden="true" /> {{ t("surveys.settings.save") }}</UiButton>
    </div>
  </div>
</template>
