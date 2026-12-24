<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import { ClipboardList, Save, Share2, Trash2 } from "lucide-vue-next";
import type { ApplicationForm, ApplicationKind } from "~/types/applications";
import ApplicationFormPreview from "~/components/applications/ApplicationFormPreview.vue";
import ApplicationFormSettings from "~/components/applications/ApplicationFormSettings.vue";
import ApplicationFormTargets from "~/components/applications/ApplicationFormTargets.vue";
import ApplicationShareModal from "~/components/applications/ApplicationShareModal.vue";
import ApplicationFormAutonotifyTab from "~/components/applications/ApplicationFormAutonotifyTab.vue";
import ApplicationTranslations from "~/components/applications/ApplicationTranslations.vue";
import FormQuestionEditor from "~/components/forms/FormQuestionEditor.vue";
import { useApplicationAccess } from "~/composables/useApplicationAccess";
import { useApplicationFormEditor } from "~/composables/useApplicationFormEditor";
import { otherLanguages, type Lang } from "~/utils/applicationTranslations";

// Form builder: questions (record fields or custom), texts and consent, targets, the other languages, a phone preview;
// share once saved. A saved volunteer form also has its automatic e-mails.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const route = useRoute();
const router = useRouter();
const toast = useToast();
const dialog = useConfirm();
const charity = useCharity();
const access = useApplicationAccess();

const formId = String(route.params.id);
const KIND_QUERY: ApplicationKind[] = ["volunteer", "beneficiary"];
const queryKind = KIND_QUERY.find((k) => k === route.query.kind) ?? "volunteer";
const charityId = () => charity.current.value?.id ?? "";
const editor = useApplicationFormEditor(charityId, formId, queryKind);
const { kind, catalog, saved, state, error, saving, attempted, meta, fields, fieldTexts, titleError } = editor;
const sharing = ref(false);
type Tab = "questions" | "settings" | "languages" | "preview" | "emails";
const TABS: Tab[] = ["questions", "settings", "languages", "preview", "emails"];
const tab = useRouteTab<Tab>("tab", "questions", TABS);
const canEdit = computed(() => access.can(kind.value, "edit"));
// The rules are read with autonotify.view and the volunteers they concern.
const showEmails = computed(() => !!saved.value && kind.value === "volunteer" && charity.hasPermission("autonotify.view") && access.can("volunteer", "view"));
const tabs = computed(() => TABS.filter((key) => key !== "emails" || showEmails.value).map((key) => ({ key, label: t(`applications.builder.tabs.${key}`) })));
const translationLang = ref<Lang>(otherLanguages(meta.language)[0]!);
watch(() => meta.language, (own) => {
  if (translationLang.value === own) translationLang.value = otherLanguages(own)[0]!;
});
// On wide screens the phone preview stays beside the editing tab (the preview tab remains for narrower ones), and
// ⌘/Ctrl+Enter inside the page saves (not from a dialog, which is teleported out of it, nor while an input method composes).
const beside = computed(() => tab.value !== "preview" && tab.value !== "emails");
function saveShortcut(event: KeyboardEvent) {
  if (event.key !== "Enter" || !(event.metaKey || event.ctrlKey) || event.defaultPrevented || event.isComposing || event.repeat) return;
  if (!canEdit.value || state.value !== "ready" || saving.value || sharing.value || tab.value === "emails") return;
  event.preventDefault();
  void save();
}
const heading = computed(() => (saved.value ? saved.value.title : t(`applications.builder.newTitle.${kind.value}`)));

usePageTitle(heading);
useUnsavedGuard(editor.dirty);
onMounted(editor.load);

async function save() {
  try {
    const form = await editor.save();
    if (!form) {
      toast.error(t("applications.builder.errors.fix"));
      const problem = editor.translationProblem.value;
      if (!meta.title.trim()) tab.value = "settings";
      else if (problem) [tab.value, translationLang.value] = ["languages", problem.lang];
      return;
    }
    toast.success(t("applications.builder.saved"));
    if (formId === "new") await router.replace(`/forms/${form.id}`);
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

function tokenRotated(form: ApplicationForm) {
  // Only the link changed; unsaved edits on the page stay as they are.
  saved.value = form;
}

async function remove() {
  if (!saved.value) return;
  const ok = await dialog.confirm({ message: t("applications.builder.deleteConfirm"), danger: true, confirmText: t("common.delete"), subject: saved.value.title });
  if (!ok) return;
  try {
    await api.delete(`/charities/${charityId()}/application-forms/${saved.value.id}`);
    editor.state.value = "loading";
    await router.push({ path: "/forms", query: { tab: "forms" } });
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}
</script>

<template>
  <div @keydown="saveShortcut">
    <PageHeader :title="heading" :description="t(`applications.kinds.${kind}`)" :icon="ClipboardList" back-to="/forms?tab=forms" :back-label="t('applications.title')">
      <template v-if="state === 'ready'" #actions>
        <UiActionBar primary="save">
          <UiButton v-if="saved" key="share" variant="outline" data-testid="builder-share" @click="sharing = true"><Share2 class="size-4" aria-hidden="true" /> {{ t("applications.forms.share") }}</UiButton>
          <UiButton v-if="saved && canEdit" key="delete" variant="ghost" data-testid="builder-delete" @click="remove"><Trash2 class="size-4" aria-hidden="true" /> {{ t("common.delete") }}</UiButton>
          <UiButton v-if="canEdit" key="save" :loading="saving" data-testid="builder-save" @click="save"><Save class="size-4" aria-hidden="true" /> {{ t("common.save") }}</UiButton>
        </UiActionBar>
      </template>
    </PageHeader>

    <UiSkeletonList v-if="state === 'loading'" :rows="5" />
    <UiErrorState v-else-if="state === 'error'" :message="error" @retry="editor.load" />
    <template v-else-if="catalog">
      <p v-if="!canEdit" class="mb-3 rounded-lg bg-slate-100 px-3 py-2 text-sm text-slate-700">{{ t("applications.builder.readOnly") }}</p>
      <UiTabs v-model="tab" :tabs="tabs" id-prefix="builder" class="mb-4" />
      <div v-if="tab === 'emails'" id="builder-panel-emails" role="tabpanel">
        <ApplicationFormAutonotifyTab v-if="saved && showEmails" :charity-id="charityId()" :form-id="saved.id" />
      </div>
      <fieldset v-else :disabled="!canEdit" :id="`builder-panel-${tab}`" role="tabpanel" class="min-w-0" :class="beside && 'xl:grid xl:grid-cols-[minmax(0,1fr)_22rem] xl:items-start xl:gap-v2-24'">
        <template v-if="tab === 'questions'">
          <FormQuestionEditor v-model="fields" :catalog="catalog.fields" :sensitive-by-default="kind === 'beneficiary'" :show-errors="attempted" />
        </template>
        <div v-else-if="tab === 'settings'" class="grid gap-6 lg:grid-cols-2">
          <ApplicationFormSettings :meta="meta" :title-error="titleError" :default-consent="catalog.default_consent_text" :default-thank-you="catalog.default_thank_you_text" :language-fixed="!!saved" />
          <ApplicationFormTargets :meta="meta" :kind="kind" :charity-id="charityId()" />
        </div>
        <ApplicationTranslations
          v-else-if="tab === 'languages'"
          v-model:lang="translationLang"
          :meta="meta"
          :fields="fields"
          :field-texts="fieldTexts"
          :catalog="catalog.fields"
          :show-errors="attempted"
        />
        <ApplicationFormPreview v-else :meta="meta" :fields="fields" :charity-name="charity.current.value?.name ?? ''" />
        <aside v-if="beside" class="hidden xl:sticky xl:top-v2-16 xl:block" :aria-label="t('applications.builder.tabs.preview')" data-testid="builder-cam-preview">
          <ApplicationFormPreview :meta="meta" :fields="fields" :charity-name="charity.current.value?.name ?? ''" />
        </aside>
      </fieldset>
    </template>
    <ApplicationShareModal :form="sharing ? saved : null" :charity-id="charityId()" :can-edit="canEdit" @close="sharing = false" @updated="tokenRotated" />
  </div>
</template>
