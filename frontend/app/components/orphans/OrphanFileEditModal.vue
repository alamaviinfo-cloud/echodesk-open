<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { OrphanDetail, OrphanFileInput, OrphanStatus } from "~/types/orphans";
import { careChanged, editForm, editPatch, type EditForm, type EditGroup } from "~/utils/orphanEdit";
import { useOrphans } from "~/composables/useOrphans";
import OrphanParentFields from "~/components/orphans/OrphanParentFields.vue";
import OrphanCareFields from "~/components/orphans/OrphanCareFields.vue";
import OrphanClassPreview from "~/components/orphans/OrphanClassPreview.vue";
import OrphanChildForm from "~/components/orphans/OrphanChildForm.vue";
import OrphanProgramForm from "~/components/orphans/OrphanProgramForm.vue";
import OrphanEducationForm from "~/components/orphans/OrphanEducationForm.vue";
import OrphanPersonalForm from "~/components/orphans/OrphanPersonalForm.vue";

// One edit window for a group of the file's fields. Only what changed is sent; a care change asks why (the
// reason lands in the care history). The form is a copy: closing without saving changes nothing.
const props = defineProps<{ orphan: OrphanDetail; group: EditGroup | null; accepted: readonly string[] | null }>();
const ACCEPTED: readonly OrphanStatus[] = ["active", "suspended"];
const emit = defineEmits<{ saved: [orphan: OrphanDetail]; close: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const orphans = useOrphans();
const form = ref<EditForm>({});
const reason = ref("");
const busy = ref(false);
const fileForm = computed({ get: () => form.value as OrphanFileInput, set: (value) => (form.value = value as EditForm) });
const patch = computed(() => (props.group ? editPatch(props.orphan, props.group, form.value) : {}));
const asksReason = computed(() => props.group === "care" && careChanged(patch.value));
/** Only an accepted file (active, suspended) joins the waiting list; one already on it can still be taken off. */
const notAccepted = computed(() => !ACCEPTED.includes(props.orphan.status) && !props.orphan.on_waiting_list);

watch(() => props.group, (group) => {
  reason.value = "";
  if (group) form.value = editForm(props.orphan, group);
}, { immediate: true });

async function save() {
  if (busy.value) return;
  const body = { ...patch.value };
  if (!Object.keys(body).length) return emit("close");
  if (asksReason.value && reason.value.trim()) body.care_change_reason = reason.value.trim();
  busy.value = true;
  try {
    emit("saved", await orphans.update(props.orphan.id, body));
    toast.success(t("orphans.edit.saved"));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <UiModal :open="!!group" size="lg" :title="group ? t(`orphans.edit.titles.${group}`) : ''" :dirty="Object.keys(patch).length > 0" @close="emit('close')">
    <form v-if="group" class="space-y-v2-16" data-testid="orphan-edit-form" @submit.prevent="save">
      <OrphanChildForm v-if="group === 'child'" v-model:form="form" />
      <OrphanProgramForm v-else-if="group === 'programme'" v-model:form="form" :not-accepted="notAccepted" :can-assign="orphan.can.edit" />
      <template v-else-if="group === 'parents'">
        <div class="grid grid-cols-1 gap-v2-16 lg:grid-cols-2">
          <div><h3 class="mb-v2-8 text-v2-body font-v2-strong">{{ t("orphans.care.father") }}</h3><OrphanParentFields v-model:form="fileForm" parent="father" /></div>
          <div><h3 class="mb-v2-8 text-v2-body font-v2-strong">{{ t("orphans.care.mother") }}</h3><OrphanParentFields v-model:form="fileForm" parent="mother" /></div>
        </div>
        <OrphanClassPreview :father="String(form.father_status ?? 'unknown')" :mother="String(form.mother_status ?? 'unknown')" :accepted="accepted" />
      </template>
      <template v-else-if="group === 'care'">
        <OrphanCareFields v-model:form="fileForm" full />
        <UiFormField v-if="asksReason" :label="t('orphans.edit.careReason')" :hint="t('orphans.edit.careReasonHint')">
          <UiInput v-model="reason" maxlength="300" data-testid="care-reason" />
        </UiFormField>
      </template>
      <OrphanEducationForm v-else-if="group === 'education'" v-model:form="form" />
      <OrphanPersonalForm v-else-if="group === 'personal'" v-model:form="form" />
      <button type="submit" class="hidden" aria-hidden="true" tabindex="-1" />
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton :loading="busy" data-testid="orphan-edit-save" @click="save">{{ t("common.save") }}</UiButton>
    </template>
  </UiModal>
</template>
