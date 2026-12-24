<script setup lang="ts">
import { computed, ref } from "vue";
import { ChevronRight, Folder, FolderOpen, FolderPlus, MoreHorizontal, Pencil, Trash2 } from "lucide-vue-next";
import type { FileFolder, FolderTreeAction } from "~/types";

const props = defineProps<{ folder: FileFolder; selectedId: string | null; canEdit: boolean }>();
const emit = defineEmits<{ select: [id: string | null]; action: [action: FolderTreeAction] }>();

const { t } = useI18n();

const expanded = ref(false);
const hasChildren = computed(() => (props.folder.children?.length ?? 0) > 0);
const isSelected = computed(() => props.selectedId === props.folder.id);
const childrenId = computed(() => `folder-children-${props.folder.id}`);
const nodeIcon = computed(() => (isSelected.value || expanded.value ? FolderOpen : Folder));

// Hover-revealed on pointer devices; always visible on touch screens and when focused/open.
const revealClass = "sm:opacity-0 sm:group-hover:opacity-100 sm:focus-visible:opacity-100";

// On pointer devices the actions float over the row end instead of reserving width, so the
// name can use it at rest; while shown they get the row's background to cover the text.
const actionsClass = computed(() =>
  isSelected.value
    ? "sm:group-hover:bg-primary-50 sm:has-[:focus-visible]:bg-primary-50 sm:has-[[aria-expanded=true]]:bg-primary-50"
    : "sm:group-hover:bg-slate-50 sm:has-[:focus-visible]:bg-slate-50 sm:has-[[aria-expanded=true]]:bg-slate-50",
);
</script>

<template>
  <li>
    <div
      data-testid="folder-node"
      class="group relative flex items-center gap-0.5 rounded-lg pr-1 transition-colors duration-150"
      :class="isSelected ? 'bg-primary-50 text-primary-700' : 'text-slate-600 hover:bg-slate-50'"
    >
      <UiIconButton
        v-if="hasChildren"
        size="sm"
        class="size-6"
        data-testid="folder-toggle"
        :label="expanded ? t('files.collapseFolder', { name: folder.name }) : t('files.expandFolder', { name: folder.name })"
        :aria-expanded="expanded"
        :aria-controls="childrenId"
        @click="expanded = !expanded"
      >
        <ChevronRight class="size-3.5 transition-transform duration-150" :class="expanded ? 'rotate-90' : ''" />
      </UiIconButton>
      <span v-else class="size-6 shrink-0" aria-hidden="true" />

      <button
        type="button"
        data-testid="folder-select"
        class="flex min-w-0 flex-1 items-center gap-1.5 rounded-md py-1.5 text-left text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        :aria-current="isSelected ? 'true' : undefined"
        @click="emit('select', folder.id)"
      >
        <component :is="nodeIcon" class="size-4 shrink-0" :class="isSelected ? 'text-primary-600' : 'text-slate-500'" aria-hidden="true" />
        <span class="truncate" :class="isSelected ? 'font-medium' : ''">{{ folder.name }}</span>
      </button>

      <div
        v-if="canEdit"
        class="flex shrink-0 items-center gap-0.5 rounded-r-lg sm:absolute sm:inset-y-0 sm:right-0 sm:pl-1 sm:pr-1"
        :class="actionsClass"
      >
        <UiDropdown width-class="w-56">
          <template #trigger="{ toggle, attrs, open: menuOpen }">
            <UiIconButton
              v-bind="attrs"
              size="sm"
              class="size-6"
              :class="menuOpen ? '' : revealClass"
              data-testid="folder-menu"
              :label="`${t('common.actions')} – ${folder.name}`"
              @click="toggle"
            >
              <MoreHorizontal class="size-4" />
            </UiIconButton>
          </template>
          <div data-testid="folder-menu-panel">
            <UiDropdownItem :icon="FolderPlus" data-testid="menu-subfolder" @select="emit('action', { type: 'create-child', folder })">
              {{ t("files.newSubfolder") }}
            </UiDropdownItem>
            <UiDropdownItem
              :icon="Pencil"
              data-testid="menu-rename"
              @select="emit('action', { type: 'rename', folder })"
            >
              {{ t("files.rename") }}
            </UiDropdownItem>
            <UiDropdownItem
              :icon="Trash2"
              danger
              data-testid="menu-delete"
              @select="emit('action', { type: 'delete', folder })"
            >
              {{ t("files.deleteFolder") }}
            </UiDropdownItem>
          </div>
        </UiDropdown>
      </div>
    </div>

    <ul
      v-if="hasChildren && expanded"
      :id="childrenId"
      class="ml-4 mt-0.5 space-y-0.5 border-l border-slate-100 pl-1.5"
    >
      <FolderTreeNode
        v-for="child in folder.children"
        :key="child.id"
        :folder="child"
        :selected-id="selectedId"
        :can-edit="canEdit"
        @select="emit('select', $event)"
        @action="emit('action', $event)"
      />
    </ul>
  </li>
</template>
