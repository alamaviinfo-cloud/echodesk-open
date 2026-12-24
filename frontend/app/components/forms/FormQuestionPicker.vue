<script setup lang="ts">
import { Database, ShieldAlert, SquarePen } from "lucide-vue-next";
import type { VolunteerRole } from "~/types";
import type { ApplicationCatalogField } from "~/types/applications";
import { ROLE_FIELD, SUGGESTED_OPTION_KEYS, parseOptions, standardDraft } from "~/utils/applicationForms";
import { CANONICAL_TYPES, newQuestion, toQuestion, type CanonicalType, type FormQuestion } from "~/utils/formQuestions";

// Adding a question: one of the form's own of any type, or a record field (the answer lands on the volunteer or
// beneficiary record).
const props = defineProps<{
  open: boolean;
  /** Record fields still free to add (none for a form without them). */
  available: ApplicationCatalogField[];
  /** New own questions start "sensitive" (aid forms). */
  sensitiveByDefault?: boolean;
}>();
const emit = defineEmits<{ close: []; add: [question: FormQuestion] }>();
const { t } = useI18n();
const api = useApi();
const charity = useCharity();

/** `preferred_roles` answers become role claims only when they name a role of the organization's catalog. */
async function roleOptions(): Promise<string[]> {
  const charityId = charity.current.value?.id;
  if (!charityId) return [];
  try {
    return (await api.get<VolunteerRole[]>(`/charities/${charityId}/volunteer-roles`)).map((role) => role.name);
  } catch {
    return [];
  }
}

async function addStandard(field: ApplicationCatalogField) {
  const options = field.key === ROLE_FIELD
    ? await roleOptions()
    : SUGGESTED_OPTION_KEYS.has(field.key) ? parseOptions(t(`applications.defaultOptions.${field.key}`)) : [];
  const draft = standardDraft(field, t(`applications.std.${field.key}`), options);
  emit("add", { ...toQuestion(draft), source: null });
}

function addOwn(type: CanonicalType) {
  emit("add", newQuestion(type, { sensitive: props.sensitiveByDefault }));
}

const ROW = "flex min-h-11 w-full items-center gap-v2-8 rounded-v2-sm px-v2-12 py-v2-8 text-start text-v2-body hover:bg-v2-subtle focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";
</script>

<template>
  <UiModal :open="open" :title="t('forms.editor.addTitle')" :size="available.length ? 'lg' : 'md'" :guard="false" @close="emit('close')">
    <div class="grid gap-v2-16" :class="available.length ? 'sm:grid-cols-2' : ''">
      <section v-if="available.length" class="space-y-1">
        <h3 class="flex items-center gap-1.5 text-v2-caption font-v2-strong uppercase text-v2-muted"><Database class="size-3.5" aria-hidden="true" /> {{ t("forms.editor.recordFields") }}</h3>
        <p class="pb-1 text-v2-caption text-v2-muted">{{ t("forms.editor.recordFieldsHint") }}</p>
        <button v-for="field in available" :key="field.key" type="button" :class="ROW" :data-testid="`pick-${field.key}`" @click="addStandard(field)">
          <span class="min-w-0 flex-1">{{ t(`applications.std.${field.key}`) }}</span>
          <ShieldAlert v-if="field.sensitive" class="size-4 shrink-0 text-v2-waiting" :aria-label="t('forms.editor.sensitive')" />
        </button>
      </section>
      <section class="space-y-1">
        <h3 class="flex items-center gap-1.5 text-v2-caption font-v2-strong uppercase text-v2-muted"><SquarePen class="size-3.5" aria-hidden="true" /> {{ t("forms.editor.ownQuestions") }}</h3>
        <button v-for="type in CANONICAL_TYPES" :key="type" type="button" :class="ROW" :data-testid="`pick-type-${type}`" @click="addOwn(type)">
          {{ t(`forms.types.${type}`) }}
        </button>
      </section>
    </div>
  </UiModal>
</template>
