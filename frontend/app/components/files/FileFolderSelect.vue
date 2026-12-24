<script setup lang="ts">
import { computed } from "vue";
import { ChevronDown } from "lucide-vue-next";
import type { FileFolder } from "~/types";
import { buildFolderPathLabels, flattenFolders } from "~/utils/folderPaths";

/**
 * Folder picker over a nested tree or flat list. Options carry the full path
 * ("Field work / Visits / Photos") so same-named subfolders
 * stay distinguishable. Attributes (aria-label, data-testid) land on
 * the <select> itself so it can be labelled outside a UiFormField.
 */
defineOptions({ inheritAttrs: false });

const props = withDefaults(
  defineProps<{
    modelValue: string;
    folders: FileFolder[];
    /** Label of the empty option ("" = no folder / all folders). */
    disabled?: boolean;
  }>(),
  { disabled: false },
);

const emit = defineEmits<{ "update:modelValue": [value: string] }>();

const { t } = useI18n();

const options = computed(() => {
  const labels = buildFolderPathLabels(props.folders);
  return flattenFolders(props.folders).map((folder) => ({
    id: folder.id,
    label: labels.get(folder.id) ?? folder.name,
  }));
});
</script>

<template>
  <div class="relative w-full">
    <select
      v-bind="$attrs"
      :value="modelValue"
      :disabled="disabled"
      class="ui-select appearance-none"
      @change="emit('update:modelValue', ($event.target as HTMLSelectElement).value)"
    >
      <option value="">{{ t("files.noFolder") }}</option>
      <option v-for="option in options" :key="option.id" :value="option.id">{{ option.label }}</option>
    </select>
    <ChevronDown class="pointer-events-none absolute right-2.5 top-1/2 size-4 -translate-y-1/2 text-slate-500" aria-hidden="true" />
  </div>
</template>
