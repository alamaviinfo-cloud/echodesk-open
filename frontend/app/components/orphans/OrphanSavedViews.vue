<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Bookmark, BookmarkPlus, ChevronDown, Trash2 } from "lucide-vue-next";
import type { FilterModel } from "~/utils/filterBar";
import { readSavedViews, removeView, saveView, savableFilters, type SavedView } from "~/utils/orphans";

// "Saved views": a filter set saved under a name in this browser only (filters, never the search text or
// any child's data). A convenience: when the browser keeps nothing, saving just says so.
const props = defineProps<{ charityId: string; modelValue: FilterModel }>();
const emit = defineEmits<{ apply: [model: FilterModel] }>();

const { t } = useI18n();
const dialog = useConfirm();
const toast = useToast();
const views = ref<SavedView[]>([]);
const refresh = () => (views.value = props.charityId ? readSavedViews(props.charityId) : []);
watch(() => props.charityId, refresh, { immediate: true });
const canSave = computed(() => Object.keys(savableFilters(props.modelValue)).length > 0);

async function save() {
  const name = await dialog.prompt({ message: t("orphans.views.namePrompt"), confirmText: t("common.save") });
  if (!name?.trim()) return;
  const saved = saveView(props.charityId, name, props.modelValue);
  if (!saved) return toast.error(t("orphans.views.notKept"));
  views.value = saved;
  toast.success(t("orphans.views.saved"));
}

async function remove(view: SavedView) {
  if (!(await dialog.confirm({ message: t("orphans.views.removeConfirm", { name: view.name }), danger: true, confirmText: t("common.delete") }))) return;
  views.value = removeView(props.charityId, view.name);
}
</script>

<template>
  <UiDropdown align="left" width-class="w-72" @open="refresh">
    <template #trigger="{ toggle, attrs }">
      <UiButton variant="outline" size="sm" v-bind="attrs" data-testid="orphan-views" @click="toggle">
        <Bookmark class="size-4" aria-hidden="true" /> {{ t("orphans.views.title") }}
        <ChevronDown class="size-4" aria-hidden="true" />
      </UiButton>
    </template>
    <template #default="{ close }">
      <p v-if="!views.length" class="px-v2-12 py-v2-8 text-v2-body-sm text-v2-muted">{{ t("orphans.views.empty") }}</p>
      <div v-for="view in views" :key="view.name" class="flex items-center gap-v2-4">
        <UiDropdownItem class="min-w-0 flex-1" @select="emit('apply', { ...view.filters })">
          <span class="truncate">{{ view.name }}</span>
        </UiDropdownItem>
        <UiIconButton size="sm" variant="ghost" :label="t('orphans.views.remove', { name: view.name })" @click="close(); remove(view)">
          <Trash2 class="size-4" aria-hidden="true" />
        </UiIconButton>
      </div>
      <UiDropdownItem :icon="BookmarkPlus" :disabled="!canSave" data-testid="orphan-views-save" @select="save">
        {{ t("orphans.views.save") }}
      </UiDropdownItem>
    </template>
  </UiDropdown>
</template>
