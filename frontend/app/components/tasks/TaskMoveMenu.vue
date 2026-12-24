<script setup lang="ts">
import { ArrowRightLeft } from "lucide-vue-next";

// "Move to section" menu — the keyboard (and touch) alternative to dragging a card.
const props = defineProps<{
  taskTitle: string;
  currentSectionId: string | null;
  targets: Array<{ id: string | null; name: string }>;
}>();

const emit = defineEmits<{ move: [sectionId: string | null] }>();
const { t } = useI18n();
</script>

<template>
  <div>
    <!-- Teleported: kanban columns scroll and would clip an inline menu. -->
    <UiDropdown align="right" width-class="w-52" teleport>
      <template #trigger="{ toggle, attrs }">
        <UiIconButton
          size="sm"
          data-testid="move-menu"
          :label="t('tasks.moveTaskNamed', { title: props.taskTitle })"
          v-bind="attrs"
          @click="toggle"
        >
          <ArrowRightLeft class="size-3.5" />
        </UiIconButton>
      </template>
      <p class="px-3 pb-1 pt-1.5 text-[11px] font-semibold uppercase text-slate-500">{{ t("tasks.moveToSection") }}</p>
      <UiDropdownItem
        v-for="target in targets"
        :key="target.id ?? 'none'"
        :active="target.id === currentSectionId"
        :disabled="target.id === currentSectionId"
        data-testid="move-target"
        @select="emit('move', target.id)"
      >
        {{ target.name }}
      </UiDropdownItem>
    </UiDropdown>
  </div>
</template>
