<script setup lang="ts">
import { reactive, ref } from "vue";
import { Plus } from "lucide-vue-next";
import type { Volunteer } from "~/types";

/**
 * "Belge ekle" on the volunteer's Documents tab: category, a note and the file, sent to today's
 * `POST …/volunteers/{id}/documents` (`volunteers.manage_documents` or `volunteers.edit`; the caller gates it). The
 * server scans the file; `UiFileUpload busy` says so while it is out.
 */
const props = defineProps<{ charityId: string; volunteerId: string }>();
const emit = defineEmits<{ uploaded: [volunteer: Volunteer] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();

const CATEGORIES = ["resume", "id_copy", "background_check", "other"] as const;
const draft = reactive({ category: "other", description: "", file: null as File | null });
const open = ref(false);
const busy = ref(false);
const categoryOptions = CATEGORIES.map((value) => ({ value, label: t(`volunteers.docCategory.${value}`) }));

async function upload() {
  if (!draft.file || busy.value) return;
  const form = new FormData();
  form.append("file", draft.file);
  form.append("category", draft.category);
  form.append("description", draft.description.trim());
  busy.value = true;
  try {
    const volunteer = await api.postFile<Volunteer>(`/charities/${props.charityId}/volunteers/${props.volunteerId}/documents`, form);
    toast.success(t("volunteers.documentUpload.done"));
    Object.assign(draft, { category: "other", description: "", file: null });
    open.value = false;
    emit("uploaded", volunteer);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <div data-testid="volunteer-document-upload">
    <div v-if="!open" class="flex justify-end">
      <UiButton variant="outline" data-testid="volunteer-document-add" @click="open = true">
        <Plus class="size-4" aria-hidden="true" /> {{ t("volunteers.documentUpload.add") }}
      </UiButton>
    </div>
    <UiSection v-else :title="t('volunteers.documentUpload.add')">
      <div class="grid grid-cols-1 gap-v2-12 md:grid-cols-2">
        <UiFormField :label="t('volunteers.docCategoryLabel')">
          <UiSelect v-model="draft.category" :options="categoryOptions" data-testid="volunteer-document-category" />
        </UiFormField>
        <UiFormField :label="t('volunteers.docDescription')"><UiInput v-model="draft.description" /></UiFormField>
        <div class="md:col-span-2">
          <UiFileUpload v-model="draft.file" accept=".pdf,image/jpeg,image/png,image/webp,.doc,.docx" :max-size-mb="10" :busy="busy" />
        </div>
      </div>
      <div class="mt-v2-12 flex justify-end gap-v2-8">
        <UiButton variant="ghost" :disabled="busy" @click="open = false">{{ t("common.cancel") }}</UiButton>
        <UiButton :disabled="!draft.file" :loading="busy" data-testid="volunteer-document-save" @click="upload">{{ t("volunteers.documentUpload.save") }}</UiButton>
      </div>
    </UiSection>
  </div>
</template>
