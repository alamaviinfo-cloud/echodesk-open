<script setup lang="ts">
import { useModules } from "~/composables/useModules";
import { menuForPermissions } from "~/utils/menu";

/**
 * How the menu looks for a role's permission set, built by the real menu's functions with this organization's
 * modules. A preview, not security.
 */
const props = defineProps<{ permissions: readonly string[] }>();
const { t } = useI18n();
const modules = useModules();
const menu = computed(() => menuForPermissions(props.permissions, modules.hasModule));
</script>

<template>
  <section class="rounded-v2-md border border-v2-border bg-v2-subtle p-v2-12" data-testid="role-menu-preview" aria-labelledby="role-menu-preview-title">
    <h3 id="role-menu-preview-title" class="text-v2-body-sm font-v2-strong text-v2-strong">{{ t("roles.preview.title") }}</h3>
    <ul class="mt-v2-8 space-y-v2-4 text-v2-body-sm text-v2-text">
      <li v-if="menu.home">{{ t(menu.home.labelKey) }}</li>
      <li v-for="area in menu.areas" :key="area.key" :data-testid="`role-menu-preview-area-${area.key}`">
        <span class="font-v2-strong">{{ t(area.labelKey) }}</span>
        <span class="text-v2-muted">: {{ area.items.map((item) => t(item.labelKey)).join(", ") }}</span>
      </li>
      <li v-if="menu.settings && !menu.areas.some((area) => area.key === 'settings')">{{ t(menu.settings.labelKey) }}</li>
    </ul>
  </section>
</template>
