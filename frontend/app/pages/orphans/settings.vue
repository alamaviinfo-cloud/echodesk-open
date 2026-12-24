<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Lock, Settings } from "lucide-vue-next";
import type { OrphanSettings } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";
import {
  draftFromSettings, settingsChanges, settingsErrors, type SettingsDraft, type SettingsError, type SettingsErrors, type SettingsField,
} from "~/utils/orphanSettings";
import OrphanSettingsFields from "~/components/orphans/OrphanSettingsFields.vue";
import { useCharityRecord } from "~/composables/useCharityRecord";

// The programme's settings: the route opens only for `orphans.settings` (its page registry entry); the page itself still
// shows them read-only to the programme team, as the server allows. One PUT with only what changed; the server checks
// the same rules (`error.orphans.*`).
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const charity = useCharity();
const orphans = useOrphans();

const canEdit = computed(() => charity.hasPermission("orphans.settings"));
const canRead = computed(() => canEdit.value || charity.hasPermission("orphans.program"));
const title = computed(() => t("orphans.settings.title"));

const draft = ref<SettingsDraft | null>(null);
const saving = ref(false);
// Problems show once a save was tried, so a field is not red while it is being typed for the first time.
const tried = ref(false);

// Tenant: the settings are held to the charity they were
// read in (`useCharityRecord`). A switch drops them and the draft in the same tick, so a draft typed in one charity is
// never saved into another, and a save answered after a switch is dropped.
const held = useCharityRecord<OrphanSettings>({
  read: () => (canRead.value ? orphans.settings() : Promise.reject(new Error("no-permission"))), // nothing is asked without it
  onSwitch: () => {
    [draft.value, tried.value, saving.value] = [null, false, false];
  },
});
const saved = held.record;
const state = held.state;
const loadError = held.error;
// A retry after a failed read shows the skeleton again, as before.
const load = () => {
  if (!saved.value) state.value = "loading";
  return held.load();
};
watch(saved, (answer, before) => {
  if (answer && answer !== before) take(answer);
});

const problems = computed<SettingsErrors>(() => (draft.value ? settingsErrors(draft.value) : {}));
const errorText = computed(() => {
  const out: Partial<Record<SettingsField, string>> = {};
  if (!tried.value) return out;
  for (const [field, problem] of Object.entries(problems.value) as [SettingsField, SettingsError | undefined][]) {
    if (problem) out[field] = problem.params ? t(problem.key, problem.params) : t(problem.key);
  }
  return out;
});
const changes = computed(() => (saved.value && draft.value ? settingsChanges(saved.value, draft.value) : {}));
const dirty = computed(() => canEdit.value && (Object.keys(changes.value).length > 0 || Object.keys(problems.value).length > 0));

function take(answer: OrphanSettings) {
  if (saved.value !== answer) saved.value = answer;
  draft.value = draftFromSettings(answer);
  tried.value = false;
}


async function save() {
  if (!canEdit.value || !saved.value || !draft.value) return;
  tried.value = true;
  if (Object.keys(problems.value).length) {
    toast.error(t("orphans.settings.fixErrors"));
    return;
  }
  const body = changes.value;
  if (!Object.keys(body).length) return;
  saving.value = true;
  const owned = held.mark();
  try {
    const answer = await orphans.saveSettings(body);
    if (!owned()) return;
    take(answer);
    toast.success(t("orphans.settings.saved"));
  } catch (err) {
    if (owned()) toast.error(api.resolveError(err));
  } finally {
    if (owned()) saving.value = false;
  }
}
</script>

<template>
  <div>
    <template v-if="!canRead || state !== 'ready' || !saved || !draft">
      <PageHeader :title="title" :icon="Settings" back-to="/orphans" :back-label="t('orphans.title')" />
      <EmptyState v-if="!canRead" :icon="Lock" :title="t('orphans.settings.noPermission')" data-testid="settings-no-permission" />
      <UiSkeletonList v-else-if="state === 'loading'" variant="cards" :rows="4" data-testid="settings-loading" />
      <UiErrorState v-else :message="loadError" data-testid="settings-error" @retry="load" />
    </template>
    <FormPage
      v-else
      :title="title"
      :description="t('orphans.settings.subtitle')"
      :icon="Settings"
      back-to="/orphans"
      :back-label="t('orphans.title')"
      :submit-label="t('common.save')"
      :dirty="dirty"
      :busy="saving"
      :disabled="!dirty"
      @submit="save"
    >
      <p v-if="!canEdit" class="rounded-v2-md bg-v2-subtle p-v2-12 text-v2-body-sm text-v2-muted" role="note" data-testid="settings-read-only">
        {{ t("orphans.settings.cam.readOnly") }}
      </p>
      <OrphanSettingsFields v-model:draft="draft" :saved="saved" :errors="errorText" :can-edit="canEdit" />
    </FormPage>
  </div>
</template>
