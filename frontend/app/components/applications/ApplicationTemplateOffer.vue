<script setup lang="ts">
import { ref, watch } from "vue";
import { LayoutTemplate } from "lucide-vue-next";
import type { ApplicationForm, ApplicationFormTemplate, ApplicationKind } from "~/types/applications";
import { LANGS, isLang, type Lang } from "~/utils/applicationTranslations";

/**
 * "Ready-made form": the ready-made forms of a kind (`GET …/application-forms/templates`). One click makes the
 * form with the template's questions and texts in tr/en/ar (the chosen language as the form's own) and opens it.
 * Shows nothing when the kind has no template or the list cannot be read (a blank form is always there).
 */
const props = defineProps<{ charityId: string; kind: ApplicationKind }>();
const emit = defineEmits<{ created: [form: ApplicationForm] }>();

const { t, locale } = useI18n();
const api = useApi();
const toast = useToast();
const router = useRouter();
const templates = ref<ApplicationFormTemplate[]>([]);
const language = ref<Lang>(isLang(locale.value) ? locale.value : "en");
const creating = ref("");

watch(() => [props.charityId, props.kind], async () => {
  templates.value = [];
  if (!props.charityId) return;
  try {
    const list = await api.get<ApplicationFormTemplate[]>(`/charities/${props.charityId}/application-forms/templates?kind=${props.kind}`);
    templates.value = Array.isArray(list) ? list : [];
  } catch {
    /* optional: the blank form stays */
  }
}, { immediate: true });

const titleOf = (template: ApplicationFormTemplate) => template.title[language.value] || template.title.tr || template.key;

async function create(template: ApplicationFormTemplate) {
  creating.value = template.key;
  try {
    const form = await api.post<ApplicationForm>(`/charities/${props.charityId}/application-forms`, {
      kind: props.kind, template: template.key, language: language.value,
    });
    emit("created", form);
    await router.push(`/forms/${form.id}`);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    creating.value = "";
  }
}
</script>

<template>
  <section v-if="templates.length" class="space-y-v2-8 rounded-v2-md border border-v2-border bg-v2-surface p-v2-12" data-testid="template-offer">
    <div class="flex flex-wrap items-end justify-between gap-v2-8">
      <p class="text-v2-body-sm text-v2-muted">{{ t("applications.templates.hint") }}</p>
      <UiFormField :label="t('applications.settings.language')" class="w-44">
        <select v-model="language" class="ui-select" data-testid="template-language">
          <option v-for="lang in LANGS" :key="lang" :value="lang" :lang="lang">{{ t(`applications.languages.${lang}`) }}</option>
        </select>
      </UiFormField>
    </div>
    <div v-for="template in templates" :key="template.key" class="flex flex-wrap items-center gap-v2-12">
      <LayoutTemplate class="size-5 shrink-0 text-v2-brand-text" aria-hidden="true" />
      <span class="min-w-0 flex-1">
        <span class="block font-v2-strong">{{ t("applications.templates.title", { title: titleOf(template) }) }}</span>
        <span class="block text-v2-caption text-v2-muted">{{ t("applications.templates.questions", { n: template.question_count }) }}</span>
      </span>
      <UiButton size="sm" :loading="creating === template.key" :disabled="!!creating" :data-testid="`template-use-${template.key}`" @click="create(template)">
        {{ t("applications.templates.use") }}
      </UiButton>
    </div>
  </section>
</template>
