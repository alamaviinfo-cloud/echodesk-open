<script setup lang="ts">
/**
 * The bodies of `/settings`' sections (one shown at a time), each entering on the spring. The page decides which one
 * is `shown`.
 */
defineProps<{ charityId: string; shown: string; canEdit: boolean }>();

const panelAttrs = (key: string) => ({ id: `settings-panel-${key}`, class: "settings-cam-section" });
</script>

<template>
  <!-- v-show keeps unsaved edits when switching sections. -->
  <div v-show="shown === 'general'" v-bind="panelAttrs('general')">
    <AdminSettingsGeneralForm :readonly="!canEdit" />
  </div>
  <div v-show="shown === 'profile'" v-bind="panelAttrs('profile')">
    <AdminSettingsProfileForm :readonly="!canEdit" :charity-id="charityId" />
  </div>
  <div v-if="shown === 'modules'" v-bind="panelAttrs('modules')">
    <AdminSettingsModules :charity-id="charityId" :readonly="!canEdit" />
  </div>
  <div v-if="shown === 'autonotify'" v-bind="panelAttrs('autonotify')">
    <AutonotifyPanel :charity-id="charityId" />
  </div>
</template>
