<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { EyeOff, LockKeyhole, Pencil } from "lucide-vue-next";
import type { IdentityInput, OrphanCustomField, OrphanIdentity } from "~/types/orphans";
import { displayValue } from "~/utils/orphanCustomFields";
import OrphanCustomForm, { type CustomSave } from "~/components/orphans/custom/OrphanCustomForm.vue";
import { useOrphans } from "~/composables/useOrphans";
import { useOrphanStepUp } from "~/composables/useOrphanStepUp";
import { identityPatch, IDENTITY_FIELDS, IDENTITY_MAX } from "~/utils/orphanEdit";
import OrphanFactList from "~/components/orphans/OrphanFactList.vue";
import OrphanStepUpModal from "~/components/orphans/OrphanStepUpModal.vue";

// Kimlik (`orphans.identity`): hidden until opened. Opening asks for the step-up of this sign-in and is written to the
// access log; the values live only in this panel and are dropped on "Gizle", on leaving the file and on another file.
// The organization's sensitive fields open, show and are edited here, with the identity.
const props = defineProps<{ orphanId: string; canEdit: boolean; customFields?: OrphanCustomField[] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const orphans = useOrphans();
const stepUp = useOrphanStepUp();
const identity = ref<OrphanIdentity | null>(null);
const form = ref<IdentityInput>({});
const editing = ref(false);
const editingCustom = ref(false);
const busy = ref(false);
const fmt = useFormat();
const sensitiveFields = computed(() => (props.customFields ?? []).filter((f) => f.sensitive && !f.retired));

const hide = () => {
  identity.value = null;
  form.value = {};
  editing.value = false;
  editingCustom.value = false;
};
watch(() => props.orphanId, hide);
onBeforeUnmount(hide);

const facts = computed(() => {
  const i = identity.value;
  if (!i) return [];
  const extra = i.beneficiary_national_id ? [{ label: t("orphans.identity.beneficiaryNumber"), value: [i.beneficiary_document_type, i.beneficiary_national_id].filter(Boolean).join(" · ") }] : [];
  const custom = sensitiveFields.value.map((field) => ({
    label: field.label,
    value: displayValue(field, (field.target === "household" ? i.household_custom : i.custom)?.[field.key], t, (v) => fmt.date(v)),
    testid: `identity-custom-${field.key}`,
  }));
  return [...IDENTITY_FIELDS.map((key) => ({ label: t(`orphans.identity.fields.${key}`), value: i[key], testid: `identity-${key}` })), ...extra, ...custom];
});

async function saveCustom(patch: CustomSave) {
  const body = {
    ...(Object.keys(patch.custom).length ? { custom: patch.custom } : {}),
    ...(Object.keys(patch.household_custom).length ? { household_custom: patch.household_custom } : {}),
  };
  if (!Object.keys(body).length) return (editingCustom.value = false);
  busy.value = true;
  try {
    await orphans.update(props.orphanId, body);
    identity.value = await orphans.openIdentity(props.orphanId);
    editingCustom.value = false;
    toast.success(t("orphans.edit.saved"));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}

async function reveal() {
  busy.value = true;
  try {
    identity.value = await stepUp.run(() => orphans.openIdentity(props.orphanId));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}

function startEdit() {
  if (!identity.value) return;
  form.value = Object.fromEntries(IDENTITY_FIELDS.map((key) => [key, identity.value![key]]));
  editing.value = true;
}

async function save() {
  if (!identity.value) return;
  const patch = identityPatch(identity.value, form.value);
  if (!Object.keys(patch).length) return (editing.value = false);
  busy.value = true;
  try {
    await orphans.update(props.orphanId, { identity: patch });
    identity.value = await orphans.openIdentity(props.orphanId);
    editing.value = false;
    toast.success(t("orphans.edit.saved"));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <UiSection :title="t('orphans.identity.title')" :description="t('orphans.identity.intro')" data-testid="orphan-identity">
    <template #action>
      <UiButton v-if="!identity" size="sm" variant="outline" :loading="busy" data-testid="identity-open" @click="reveal"><LockKeyhole class="size-4" aria-hidden="true" /> {{ t("orphans.identity.open") }}</UiButton>
      <div v-else class="flex gap-v2-8">
        <UiButton v-if="canEdit && !editing && !editingCustom" size="sm" variant="outline" data-testid="identity-edit" @click="startEdit"><Pencil class="size-4" aria-hidden="true" /> {{ t("common.edit") }}</UiButton>
        <UiButton v-if="canEdit && sensitiveFields.length && !editing && !editingCustom" size="sm" variant="outline" data-testid="identity-custom-edit" @click="editingCustom = true"><Pencil class="size-4" aria-hidden="true" /> {{ t("orphanFields.values.editSensitive") }}</UiButton>
        <UiButton size="sm" variant="ghost" data-testid="identity-hide" @click="hide"><EyeOff class="size-4" aria-hidden="true" /> {{ t("orphans.identity.hide") }}</UiButton>
      </div>
    </template>
    <p v-if="!identity" class="text-v2-body-sm text-v2-muted">{{ t("orphans.identity.locked") }}</p>
    <form v-else-if="editing" class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2" data-testid="identity-form" @submit.prevent="save">
      <UiFormField v-for="key in IDENTITY_FIELDS" :key="key" :label="t(`orphans.identity.fields.${key}`)">
        <UiInput v-model="form[key]" :maxlength="IDENTITY_MAX[key]" autocomplete="off" />
      </UiFormField>
      <div class="flex justify-end gap-v2-8 sm:col-span-2">
        <UiButton variant="outline" type="button" @click="editing = false">{{ t("common.cancel") }}</UiButton>
        <UiButton type="submit" :loading="busy" data-testid="identity-save">{{ t("common.save") }}</UiButton>
      </div>
    </form>
    <OrphanCustomForm v-else-if="editingCustom" :fields="sensitiveFields" :file="identity.custom ?? {}" :household="identity.household_custom ?? {}" :busy="busy" @save="saveCustom" @cancel="editingCustom = false" />
    <OrphanFactList v-else :items="facts" />
    <OrphanStepUpModal :open="stepUp.open.value" @verified="stepUp.verified" @close="stepUp.cancel" />
  </UiSection>
</template>
