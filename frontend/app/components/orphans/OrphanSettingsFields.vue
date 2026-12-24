<script setup lang="ts">
import type { OrphanSettings } from "~/types/orphans";
import type { SettingsDraft, SettingsField } from "~/utils/orphanSettings";
import OrphanSettingsIntake from "~/components/orphans/OrphanSettingsIntake.vue";
import OrphanSettingsExit from "~/components/orphans/OrphanSettingsExit.vue";
import OrphanSettingsCodes from "~/components/orphans/OrphanSettingsCodes.vue";
import OrphanSettingsCare from "~/components/orphans/OrphanSettingsCare.vue";
import OrphanSettingsScore from "~/components/orphans/OrphanSettingsScore.vue";

// The five parts of the orphan programme's settings, read-only without `orphans.settings`. Each part is a `UiSection`,
// so inside `FormPage` they make the form's index.
defineProps<{ saved: OrphanSettings; errors: Partial<Record<SettingsField, string>>; canEdit: boolean }>();
const draft = defineModel<SettingsDraft>("draft", { required: true });
</script>

<template>
  <fieldset :disabled="!canEdit" class="m-0 min-w-0 space-y-v2-24 border-0 p-0" data-testid="settings-fields">
    <OrphanSettingsIntake v-model:draft="draft" :errors="errors" />
    <OrphanSettingsExit v-model:draft="draft" :errors="errors" />
    <OrphanSettingsCodes
      v-model:draft="draft"
      :errors="errors"
      :next-file-number="saved.next_file_number"
      :saved-prefix="saved.file_prefix"
    />
    <OrphanSettingsCare v-model:draft="draft" :errors="errors" />
    <OrphanSettingsScore v-model:draft="draft" :errors="errors" />
  </fieldset>
</template>
