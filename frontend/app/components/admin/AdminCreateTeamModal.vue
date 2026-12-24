<script setup lang="ts">
import type { Team } from "~/types";
import { TEAM_COLORS } from "~/utils/teamColors";

const props = defineProps<{ open: boolean; charityId: string }>();
const emit = defineEmits<{ close: []; created: [team: Team] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const draft = reactive({ name: "", description: "", icon: "users", color: "slate" });
const nameError = ref("");
const creating = ref(false);

const colorOptions = computed(() => TEAM_COLORS.map((c) => ({ value: c, label: t(`teams.colors.${c}`) })));

watch(() => props.open, (open) => {
  if (!open) return;
  Object.assign(draft, { name: "", description: "", icon: "users", color: "slate" });
  nameError.value = "";
});

async function create() {
  nameError.value = draft.name.trim() ? "" : t("common.required");
  if (nameError.value) return;
  creating.value = true;
  try {
    const team = await api.post<Team>(`/charities/${props.charityId}/teams`, { ...draft, name: draft.name.trim() });
    toast.success(t("teams.created"));
    emit("created", team);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    creating.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" :title="t('teams.newTeam')" layer="top" @close="emit('close')">
    <form id="create-team-form" class="space-y-3" @submit.prevent="create">
      <UiFormField :label="t('common.name')" :error="nameError" required>
        <UiInput v-model="draft.name" data-testid="team-name" />
      </UiFormField>
      <UiFormField :label="t('common.description')">
        <UiTextarea v-model="draft.description" :rows="3" />
      </UiFormField>
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <UiFormField :label="t('teams.icon')" :hint="t('teams.iconHint')">
          <UiInput v-model="draft.icon" placeholder="users" />
        </UiFormField>
        <UiFormField :label="t('teams.color')">
          <UiSelect v-model="draft.color" :options="colorOptions" />
        </UiFormField>
      </div>
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton type="submit" form="create-team-form" :loading="creating">{{ t("teams.create") }}</UiButton>
    </template>
  </UiModal>
</template>
