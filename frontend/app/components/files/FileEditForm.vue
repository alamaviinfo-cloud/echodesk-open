<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import type { FileUpdateBody } from "~/composables/useFileSave";
import type { CharityFile, FileFolder } from "~/types";
import FileFolderSelect from "./FileFolderSelect.vue";

/**
 * A file's editable details (name, folder, tags, expiry, sensitive); the caller places the Save button (`form`) and
 * sends the change (`useFileSave` in the list), so a body that unmounts mid-save never loses the answer.
 */
const props = defineProps<{
  charityId: string;
  /** The file being edited; the form takes its values again whenever another copy is passed. */
  file: CharityFile | null;
  formId: string;
  /** When provided, the file can be moved to another folder. */
  folders?: FileFolder[];
}>();

const emit = defineEmits<{ submit: [body: FileUpdateBody, moved: boolean] }>();

const { t } = useI18n();

const form = reactive({ name: "", tags: [] as string[], expires_at: "", is_sensitive: false, folder_id: "" });
const nameError = ref("");

const canMove = computed(() => (props.folders?.length ?? 0) > 0);

watch(
  () => props.file,
  (file) => {
    if (!file) return;
    form.name = file.name;
    form.tags = [...file.tags];
    form.expires_at = file.expires_at ?? "";
    form.is_sensitive = file.is_sensitive;
    form.folder_id = file.folder_id ?? "";
    nameError.value = "";
  },
  { immediate: true },
);

function save() {
  const file = props.file;
  if (!file) return;
  if (!form.name.trim()) {
    nameError.value = t("common.required");
    return;
  }
  const moved = canMove.value && form.folder_id !== (file.folder_id ?? "");
  const body: FileUpdateBody = {
    name: form.name.trim(),
    tags: form.tags,
    expires_at: form.expires_at || null,
    is_sensitive: form.is_sensitive,
  };
  if (moved) body.folder_id = form.folder_id || null;
  emit("submit", body, moved);
}
</script>

<template>
  <form :id="formId" class="space-y-4" data-testid="file-edit-form" @submit.prevent="save">
    <UiFormField :label="t('files.name')" required :error="nameError">
      <UiInput v-model="form.name" />
    </UiFormField>
    <UiFormField v-if="canMove" :label="t('files.folder')" :hint="t('files.moveHint')">
      <FileFolderSelect v-model="form.folder_id" :folders="folders ?? []" data-testid="edit-folder-select" />
    </UiFormField>
    <UiFormField :label="t('files.tags')">
      <UiTagInput v-model="form.tags" :placeholder="t('files.tagsPlaceholder')" />
    </UiFormField>
    <UiFormField :label="t('files.expiresAt')">
      <UiInput v-model="form.expires_at" type="date" />
    </UiFormField>
    <label class="flex cursor-pointer items-center gap-2">
      <input v-model="form.is_sensitive" type="checkbox" class="size-4 accent-v2-brand" />
      <span class="text-sm">{{ t("files.sensitive") }}</span>
    </label>
  </form>
</template>
