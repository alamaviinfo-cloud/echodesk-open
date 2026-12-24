<script setup lang="ts">
import { reactive, ref } from "vue";
import type { ApplyAnswer, PublicApplicationField } from "~/types/applications";
import type { DraftField } from "~/utils/applicationForms";
import type { FormMeta } from "~/composables/useApplicationFormEditor";
import ApplyConsent from "~/components/apply/ApplyConsent.vue";
import ApplyField from "~/components/apply/ApplyField.vue";

// How the form looks to an applicant on a phone (try the inputs; nothing is sent).
const props = defineProps<{ meta: FormMeta; fields: DraftField[]; charityName: string }>();
const { t } = useI18n();
const answers = reactive<Record<string, ApplyAnswer>>({});
const consent = ref(false);

const publicFields = computed<PublicApplicationField[]>(() =>
  props.fields.map((f) => ({
    id: f.uid, label: f.label || t("applications.builder.untitled"), help_text: f.help_text, field_type: f.field_type,
    options: f.options, required: f.locked || f.required, maps_to: f.maps_to,
  })),
);
</script>

<template>
  <div class="mx-auto w-full max-w-sm rounded-[2rem] border-8 border-slate-800 bg-slate-50 shadow-xl" data-testid="form-preview">
    <div class="max-h-[70vh] space-y-4 overflow-y-auto p-4">
      <p class="text-center text-xs font-medium uppercase tracking-wide text-slate-500">{{ t("applications.builder.previewNote") }}</p>
      <p class="text-sm font-semibold text-slate-700">{{ charityName }}</p>
      <div class="space-y-4 rounded-2xl bg-card p-4 shadow-sm">
        <h2 class="text-xl font-semibold leading-tight">{{ meta.title || t("applications.builder.untitled") }}</h2>
        <p v-if="meta.intro" class="whitespace-pre-line text-sm text-slate-600">{{ meta.intro }}</p>
        <ApplyField v-for="field in publicFields" :key="field.id" v-model="answers[field.id]" :field="field" :max-file-mb="10" />
        <ApplyConsent v-model="consent" :text="meta.consent_text" :charity-name="charityName" />
        <UiButton class="h-12 w-full" disabled>{{ t("apply.submit") }}</UiButton>
      </div>
    </div>
  </div>
</template>
