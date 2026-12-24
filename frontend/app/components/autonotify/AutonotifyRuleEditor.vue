<script setup lang="ts">
import { RotateCcw } from "lucide-vue-next";
import type { TabItem } from "~/components/ui/Tabs.vue";
import type { AutoNotifyLocale, AutoNotifyRule, AutoNotifyRuleUpdate, AutoNotifyTextField } from "~/types/autonotify";
import type { AutoNotifyRulesController } from "~/composables/useAutoNotify";
import { useAutoNotifyWords } from "~/composables/useAutoNotifyWords";
import { AUTONOTIFY_LOCALES, CATEGORY_VARIANT, draftOf, draftProblems, offsetInRange, templatePatch, type TextDraft } from "~/utils/autonotify";

/**
 * One rule's timing and texts (tr, en, ar) with the live preview. Saving sends only what changed. Resetting
 * puts back the built-in text (one language) or the whole rule; for a record (`rule.scope`) both go back to the
 * organization's own setting instead. Without `autonotify.manage` everything is read-only, the preview still works.
 */
const props = defineProps<{ rule: AutoNotifyRule; ctl: AutoNotifyRulesController; canManage: boolean }>();
const emit = defineEmits<{ close: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const words = useAutoNotifyWords();
const draft = ref<TextDraft>(draftOf(props.rule));
const offset = ref<number | null>(props.rule.offset_minutes);
const charity = useCharity();
const locale = ref<AutoNotifyLocale>(charity.current.value?.default_locale === "tr" ? "tr" : "en");
const saving = ref(false);
const scoped = computed(() => !!props.rule.scope);
const readonly = computed(() => !props.canManage);

const problems = computed(() => draftProblems(props.rule, draft.value));
const problemOf = (lang: AutoNotifyLocale) => {
  const out: Partial<Record<AutoNotifyTextField, string>> = {};
  for (const [key, code] of Object.entries(problems.value)) {
    const [owner, field] = key.split(".") as [AutoNotifyLocale, AutoNotifyTextField];
    if (owner === lang && code) out[field] = api.resolveError({ detail: code, status: 422 });
  }
  return out;
};
const offsetOk = computed(() => offset.value === null || offsetInRange(props.rule, offset.value));
const patch = computed(() => templatePatch(props.rule, draft.value));
const dirty = computed(() => Object.keys(patch.value).length > 0 || offset.value !== props.rule.offset_minutes);
const languageTabs = computed<TabItem[]>(() => AUTONOTIFY_LOCALES.map((lang) => {
  const count = Object.keys(problemOf(lang)).length;
  return { key: lang, label: t(`autonotify.ui.languages.${lang}`), count: count || undefined };
}));
const resetWord = computed(() => (scoped.value ? "Org" : "Default"));

async function close() {
  if (dirty.value && props.canManage && !(await dialog.confirm({
    title: t("common.discardTitle"), message: t("common.discardMessage"), confirmText: t("common.discard"), cancelText: t("common.keepEditing"),
  }))) return;
  emit("close");
}

async function save() {
  if (Object.keys(problems.value).length || !offsetOk.value) {
    toast.error(t("autonotify.ui.editor.fixFirst"));
    return;
  }
  saving.value = true;
  try {
    const body = {
      ...(offset.value !== props.rule.offset_minutes ? { offset_minutes: offset.value } : {}),
      ...(Object.keys(patch.value).length ? { templates: patch.value } : {}),
    };
    await props.ctl.update(props.rule.key, body);
    toast.success(t("autonotify.ui.saved.rule"));
    emit("close");
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}

async function resetLanguage() {
  if (!(await dialog.confirm({ message: t(`autonotify.ui.editor.resetLanguage${resetWord.value}Confirm`, { language: t(`autonotify.ui.languages.${locale.value}`) }) }))) return;
  try {
    const lang = locale.value;
    const templates: AutoNotifyRuleUpdate["templates"] = {};
    templates[lang] = null;
    const updated = await props.ctl.update(props.rule.key, { templates });
    draft.value = { ...draft.value, [lang]: draftOf(updated)[lang] };
    toast.success(t("autonotify.ui.saved.reset"));
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

async function resetRule() {
  if (!(await dialog.confirm({ message: t(`autonotify.ui.editor.resetRule${resetWord.value}Confirm`), danger: true }))) return;
  try {
    await props.ctl.reset(props.rule.key);
    toast.success(t("autonotify.ui.saved.reset"));
    emit("close");
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}
</script>

<template>
  <UiDrawer :open="true" :title="words.ruleLabel(rule)" width-class="sm:w-[760px]" @close="close">
    <div class="flex-1 space-y-v2-24 overflow-y-auto p-v2-16" data-testid="autonotify-editor">
      <div class="space-y-v2-8">
        <p class="flex flex-wrap items-center gap-v2-8 text-v2-body-sm text-v2-text">
          <UiBadge :variant="CATEGORY_VARIANT[rule.category]">{{ t(`autonotify.ui.category.${rule.category}`) }}</UiBadge>
          {{ words.whenText(rule) }} · {{ words.audienceLabel(rule) }}
        </p>
        <p class="text-v2-caption text-v2-muted">{{ t(`autonotify.ui.category.${rule.category}Hint`) }}</p>
        <AutonotifyTransactionalNote v-if="rule.transactional_note && canManage" />
        <p v-if="scoped" class="text-v2-caption text-v2-muted" role="note" data-testid="autonotify-editor-scoped">{{ t("autonotify.ui.editor.scopedNote") }}</p>
        <p v-if="readonly" class="text-v2-caption text-v2-muted" role="note">{{ t("autonotify.ui.readOnly") }}</p>
      </div>
      <AutonotifyTimingField v-if="offset !== null" v-model="offset" :rule="rule" :disabled="readonly" />
      <div class="space-y-v2-16">
        <UiTabs :model-value="locale" :tabs="languageTabs" variant="pills" id-prefix="autonotify-lang" @update:model-value="locale = $event as AutoNotifyLocale" />
        <div :id="`autonotify-lang-panel-${locale}`" role="tabpanel" :aria-labelledby="`autonotify-lang-tab-${locale}`" class="space-y-v2-16">
          <AutonotifyTextFields v-model="draft[locale]" :rule="rule" :locale="locale" :problems="problemOf(locale)" :readonly="readonly" />
          <UiButton v-if="canManage && rule.templates[locale].customized.length" variant="ghost" size="sm" data-testid="autonotify-reset-language" @click="resetLanguage">
            <RotateCcw class="size-4" aria-hidden="true" /> {{ t(`autonotify.ui.editor.resetLanguage${resetWord}`) }}
          </UiButton>
        </div>
      </div>
      <AutonotifyPreview
        :rule="rule"
        :client="ctl.client"
        :locale="locale"
        :draft="draft[locale]"
        :blocked="Object.keys(problemOf(locale)).length > 0"
        :can-manage="canManage"
      />
    </div>
    <footer role="none" class="flex shrink-0 flex-wrap items-center gap-v2-8 border-t border-v2-border px-v2-16 py-v2-12">
      <UiButton
        v-if="canManage && (scoped ? rule.overridden.scope : rule.overridden.org)"
        variant="ghost"
        size="sm"
        class="me-auto"
        data-testid="autonotify-reset-rule"
        @click="resetRule"
      >
        <RotateCcw class="size-4" aria-hidden="true" /> {{ t(`autonotify.ui.editor.resetRule${resetWord}`) }}
      </UiButton>
      <span v-else class="me-auto" />
      <UiButton variant="outline" @click="close">{{ t(canManage ? "common.cancel" : "common.close") }}</UiButton>
      <UiButton v-if="canManage" :loading="saving" :disabled="!dirty" data-testid="autonotify-save" @click="save">{{ t("common.save") }}</UiButton>
    </footer>
  </UiDrawer>
</template>
