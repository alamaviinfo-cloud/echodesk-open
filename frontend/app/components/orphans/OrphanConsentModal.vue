<script setup lang="ts">
import { computed, ref } from "vue";
import type { ConsentInput } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";
import { AlertTriangle } from "lucide-vue-next";
import {
  CHILD_ASSENTS, CONSENT_METHODS, CONSENT_PURPOSES, LEGAL_REPRESENTATIVES, assentBand, assentHolds, assentWarningFor, choiceOptions,
} from "~/utils/orphans";
import { todayIso } from "~/utils/date";

/** The child's birth date as the file has it: the age band of the consent day comes from it. */
export interface ChildBirth {
  date: string | null;
  estimated: boolean;
}

// A new consent record. A verbal consent needs a witness; the child's own say is asked by age (the server keeps the
// age band of that day). With the file's birth date the window says up front what the server will hold: an unknown
// or estimated age, and a consent that will not hold (a refusal, or no assent from 12).
const props = defineProps<{ orphanId: string; birth?: ChildBirth }>();
const emit = defineEmits<{ saved: []; close: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const orphans = useOrphans();
const form = ref<Required<ConsentInput>>({
  purpose: "registration", given_by_type: "custodial_parent", given_by_name: "", child_assent: "not_asked", method: "signature",
  witness_name: "", language: "", text_version: "", given_on: todayIso(), valid_until: null,
});
const busy = ref(false);
const witnessMissing = computed(() => form.value.method === "verbal_witness" && !form.value.witness_name.trim());
const ready = computed(() => !!form.value.given_on && !witnessMissing.value);
const band = computed(() => assentBand(props.birth?.date, form.value.given_on));
const ageNote = computed(() => {
  const warning = props.birth ? assentWarningFor(props.birth) : "";
  return warning === "age_unknown" ? t("orphans.consents.check.ageUnknown") : warning ? t(`orphans.consents.warnings.${warning}`) : "";
});
const holdNote = computed(() => {
  if (assentHolds(band.value, form.value.child_assent)) return "";
  return form.value.child_assent === "refused" ? t("orphans.consents.check.refused") : t("orphans.consents.check.assentNeeded");
});

async function save() {
  if (!ready.value || busy.value) return;
  busy.value = true;
  const f = form.value;
  try {
    await orphans.addConsent(props.orphanId, {
      ...f, given_by_name: f.given_by_name.trim(), witness_name: f.witness_name.trim(), language: f.language.trim(),
      text_version: f.text_version.trim(), valid_until: f.valid_until || null,
    });
    toast.success(t("orphans.consents.saved"));
    emit("saved");
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <UiModal open size="md" :title="t('orphans.consents.add')" @close="emit('close')">
    <form class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2" data-testid="orphan-consent-form" @submit.prevent="save">
      <UiFormField :label="t('orphans.consents.purpose')" required class="sm:col-span-2">
        <UiSelect v-model="form.purpose" :options="choiceOptions(t, 'orphans.consentPurposes', CONSENT_PURPOSES)" data-testid="consent-purpose" />
      </UiFormField>
      <UiFormField :label="t('orphans.consents.givenByType')" required>
        <UiSelect v-model="form.given_by_type" :options="choiceOptions(t, 'orphans.legalRep', LEGAL_REPRESENTATIVES)" />
      </UiFormField>
      <UiFormField :label="t('orphans.consents.givenByName')">
        <UiInput v-model="form.given_by_name" maxlength="200" />
      </UiFormField>
      <UiFormField :label="t('orphans.consents.method')" required>
        <UiSelect v-model="form.method" :options="choiceOptions(t, 'orphans.consents.methods', CONSENT_METHODS)" data-testid="consent-method" />
      </UiFormField>
      <UiFormField :label="t('orphans.consents.witness')" :required="form.method === 'verbal_witness'" :error="witnessMissing ? t('errors.error.orphans.witness_required') : ''">
        <UiInput v-model="form.witness_name" maxlength="200" data-testid="consent-witness" />
      </UiFormField>
      <UiFormField :label="t('orphans.consents.childAssent')" :hint="t('orphans.consents.childAssentHint')" class="sm:col-span-2">
        <UiSelect v-model="form.child_assent" :options="choiceOptions(t, 'orphans.consents.assents', CHILD_ASSENTS)" data-testid="consent-assent" />
      </UiFormField>
      <div v-if="band || ageNote || holdNote" class="space-y-v2-4 text-v2-body-sm sm:col-span-2" aria-live="polite">
        <p v-if="band" class="text-v2-muted" data-testid="consent-band">{{ t("orphans.consents.bandOnDay", { band: t(`orphans.consents.bands.${band}`) }) }}</p>
        <p v-if="ageNote" class="flex items-start gap-v2-4 text-v2-waiting" data-testid="consent-age-warning">
          <AlertTriangle class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ ageNote }}
        </p>
        <p v-if="holdNote" class="flex items-start gap-v2-4 text-v2-waiting" data-testid="consent-hold-note">
          <AlertTriangle class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ holdNote }}
        </p>
      </div>
      <UiFormField :label="t('orphans.consents.language')"><UiInput v-model="form.language" maxlength="20" /></UiFormField>
      <UiFormField :label="t('orphans.consents.textVersion')"><UiInput v-model="form.text_version" maxlength="40" /></UiFormField>
      <UiFormField :label="t('orphans.consents.givenOn')" required><UiInput v-model="form.given_on" type="date" /></UiFormField>
      <UiFormField :label="t('orphans.documents.validUntilLabel')">
        <UiInput type="date" :model-value="form.valid_until ?? ''" @update:model-value="form.valid_until = $event || null" />
      </UiFormField>
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton :disabled="!ready" :loading="busy" data-testid="consent-save" @click="save">{{ t("common.save") }}</UiButton>
    </template>
  </UiModal>
</template>
