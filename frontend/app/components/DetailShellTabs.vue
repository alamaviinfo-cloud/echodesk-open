<script setup lang="ts">
import { computed } from "vue";
import { ChevronDown } from "lucide-vue-next";
import UiButton from "~/components/ui/Button.vue";
import UiDropdown from "~/components/ui/Dropdown.vue";
import UiDropdownItem from "~/components/ui/DropdownItem.vue";
import UiTabs, { type TabItem } from "~/components/ui/Tabs.vue";

/**
 * The tab row of `DetailShell`: the shown tabs, then "More ▾" with the sections not shown yet. When the open
 * section is one of those (`moreInPlace`), the button carries its name and icon and is the panel's label.
 */
const props = defineProps<{ modelValue: string; tabs: TabItem[]; more: TabItem[]; idPrefix: string }>();
const emit = defineEmits<{ "update:modelValue": [key: string]; choose: [key: string] }>();
const { t } = useI18n();
const open = computed(() => props.more.find((item) => item.key === props.modelValue) ?? null);
</script>

<template>
  <div class="flex items-end gap-v2-8 border-b border-v2-border" data-testid="detail-tabs">
    <UiTabs
      class="min-w-0 flex-1 [&_[role=tablist]]:border-b-0"
      :model-value="modelValue"
      :tabs="tabs"
      :id-prefix="idPrefix"
      :dense="tabs.length > 6"
      @update:model-value="(key: string) => emit('update:modelValue', key)"
    />
    <UiDropdown v-if="more.length" teleport>
      <template #trigger="{ toggle, attrs }">
        <UiButton
          :id="open ? `${idPrefix}-tab-${open.key}` : undefined"
          variant="ghost"
          size="sm"
          class="mb-v2-4 shrink-0"
          :class="open ? 'font-semibold text-v2-brand-text' : undefined"
          v-bind="attrs"
          :data-open="open?.key"
          data-testid="detail-tabs-more"
          @click="toggle"
        >
          <component :is="open.icon" v-if="open?.icon" class="size-4" aria-hidden="true" />
          {{ open ? open.label : t("ui.detailShell.more") }}
          <ChevronDown class="size-4" aria-hidden="true" />
        </UiButton>
      </template>
      <UiDropdownItem v-for="item in more" :key="item.key" :icon="item.icon" :checked="open ? item.key === open.key : undefined" @select="emit('choose', item.key)">
        {{ item.label }}
      </UiDropdownItem>
    </UiDropdown>
  </div>
</template>
