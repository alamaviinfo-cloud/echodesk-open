<script setup lang="ts">
import { Search } from "lucide-vue-next";

/**
 * The full menu on phones and tablets (Menu tab, organization mark): search and the language switch the compact header
 * leaves out, then the whole navigation.
 */
defineProps<{ open: boolean }>();
const emit = defineEmits<{ close: [] }>();

const { t } = useI18n();
const palette = useCommandPalette();
</script>

<template>
  <UiDrawer :open="open" side="left" bare :label="t('nav.label')" width-class="w-[85vw] max-w-xs" @close="emit('close')">
    <div id="mobile-nav" class="flex min-h-0 flex-1 flex-col">
      <div class="flex items-center gap-2 px-3 pt-3">
        <button
          type="button"
          class="flex h-11 min-w-0 flex-1 items-center gap-2 rounded-full border border-border bg-muted/40 px-4 text-sm text-muted-foreground transition-colors duration-150 active:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          data-testid="menu-search"
          @click="palette.show()"
        >
          <Search class="size-4 shrink-0" aria-hidden="true" />
          <span class="truncate">{{ t("commandPalette.trigger") }}</span>
        </button>
        <UiCloseButton :aria-label="t('common.closeMenu')" @click="emit('close')" />
      </div>
      <AppSidebar class="min-h-0 flex-1" @navigate="emit('close')" />
      <div class="flex shrink-0 items-center justify-between gap-3 border-t border-border px-5 py-3">
        <span class="text-sm font-medium text-muted-foreground">{{ t("common.language") }}</span>
        <AuthLocaleSwitch account />
      </div>
    </div>
  </UiDrawer>
</template>
