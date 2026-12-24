<script setup lang="ts">
import { ref, watch } from "vue";
import { ChevronRight, ClipboardList, FilePlus2, Globe, ListChecks } from "lucide-vue-next";
import type { ApplicationKind } from "~/types/applications";
import { useApplicationAccess } from "~/composables/useApplicationAccess";
import ApplicationTemplateOffer from "~/components/applications/ApplicationTemplateOffer.vue";

/**
 * A new form: who fills it in? People from outside (an application form, then its kind), or a survey. Each choice shows
 * only with its module and permission. A volunteer form starts blank or from a ready-made template.
 */
const props = defineProps<{ open: boolean }>();
const emit = defineEmits<{ close: [] }>();

const { t } = useI18n();
const router = useRouter();
const charity = useCharity();
const modules = useModules();
const access = useApplicationAccess();

type Step = "who" | "kind" | "start";
/** Kinds that have ready-made forms to start from. */
const TEMPLATE_KINDS = new Set<ApplicationKind>(["volunteer"]);
const step = ref<Step>("who");
const startKind = ref<ApplicationKind>("volunteer");

const canExternal = computed(() => access.editKinds.value.length > 0);
const canSurvey = computed(() => modules.hasModule("surveys") && charity.hasPermission("surveys.manage"));

watch(() => props.open, (open) => {
  if (open) step.value = "who";
});

async function go(to: string) {
  emit("close");
  await router.push(to);
}

function pickKind(kind: ApplicationKind) {
  if (!TEMPLATE_KINDS.has(kind)) return go(`/forms/new?kind=${kind}`);
  startKind.value = kind;
  step.value = "start";
}

function external() {
  const kinds = access.editKinds.value;
  if (kinds.length === 1) return pickKind(kinds[0]!);
  step.value = "kind";
}

const kindHint = (kind: ApplicationKind) => t(`applications.kindHints.${kind}`);
const ROW = "flex min-h-11 w-full items-center gap-v2-12 rounded-v2-md border border-v2-border bg-v2-surface px-v2-12 py-v2-8 text-start hover:bg-v2-subtle focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";
</script>

<template>
  <UiModal :open="open" :title="t(`forms.chooser.title.${step}`)" size="md" :guard="false" @close="emit('close')">
    <div v-if="step === 'who'" class="space-y-v2-8" data-testid="chooser-who">
      <p class="text-v2-body-sm text-v2-muted">{{ t("forms.chooser.whoHint") }}</p>
      <button v-if="canExternal" type="button" :class="ROW" data-testid="chooser-external" @click="external">
        <Globe class="size-5 shrink-0 text-v2-brand-text" aria-hidden="true" />
        <span class="min-w-0 flex-1"><span class="block font-v2-strong">{{ t("forms.chooser.external") }}</span><span class="block text-v2-caption text-v2-muted">{{ t("forms.chooser.externalHint") }}</span></span>
        <ChevronRight class="size-4 shrink-0 rtl:-scale-x-100" aria-hidden="true" />
      </button>
      <p v-if="!canExternal" class="text-v2-body-sm text-v2-muted">{{ t("forms.chooser.none") }}</p>
      <button v-if="canSurvey" type="button" class="inline-flex min-h-11 items-center gap-v2-8 text-v2-body-sm font-v2-strong text-v2-brand-text hover:underline" data-testid="chooser-survey" @click="go('/surveys?new=1')">
        <ListChecks class="size-4" aria-hidden="true" /> {{ t("forms.chooser.survey") }}
      </button>
    </div>

    <div v-else-if="step === 'kind'" class="space-y-v2-8" data-testid="chooser-kind">
      <button v-for="kind in access.editKinds.value" :key="kind" type="button" :class="ROW" :data-testid="`chooser-kind-${kind}`" @click="pickKind(kind)">
        <ClipboardList class="size-5 shrink-0 text-v2-brand-text" aria-hidden="true" />
        <span class="min-w-0 flex-1"><span class="block font-v2-strong">{{ t(`applications.kinds.${kind}`) }}</span><span class="block text-v2-caption text-v2-muted">{{ kindHint(kind) }}</span></span>
      </button>
    </div>

    <div v-else class="space-y-v2-8" data-testid="chooser-start">
      <button type="button" :class="ROW" data-testid="chooser-blank" @click="go(`/forms/new?kind=${startKind}`)">
        <FilePlus2 class="size-5 shrink-0 text-v2-brand-text" aria-hidden="true" />
        <span class="min-w-0 flex-1"><span class="block font-v2-strong">{{ t("forms.chooser.blank") }}</span><span class="block text-v2-caption text-v2-muted">{{ kindHint(startKind) }}</span></span>
        <ChevronRight class="size-4 shrink-0 rtl:-scale-x-100" aria-hidden="true" />
      </button>
      <ApplicationTemplateOffer v-if="charity.current.value?.id" :charity-id="charity.current.value.id" :kind="startKind" @created="emit('close')" />
    </div>

    <template v-if="step !== 'who'" #footer>
      <UiButton variant="outline" data-testid="chooser-back" @click="step = 'who'">{{ t("common.back") }}</UiButton>
    </template>
  </UiModal>
</template>
