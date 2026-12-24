<script setup lang="ts">
import { Plus, Trash2 } from "lucide-vue-next";
import type { VolunteerNewModel } from "~/composables/useVolunteerNewForm";

/** Skills and languages of a new volunteer, kept on the page and sent once the volunteer is created. */
const props = defineProps<{ model: VolunteerNewModel }>();

const { t } = useI18n();
const m = props.model;
const skill = m.skillDraft;
const lang = m.languageDraft;
const PROFICIENCIES = ["beginner", "intermediate", "expert"] as const;
const LANG_LEVELS = ["basic", "conversational", "fluent", "native"] as const;
const languageSkills = (l: { can_read: boolean; can_write: boolean; can_speak: boolean }) =>
  [l.can_read && t("volunteers.canRead"), l.can_write && t("volunteers.canWrite"), l.can_speak && t("volunteers.canSpeak")].filter(Boolean).join(", ");
const row = "flex flex-wrap items-center gap-v2-8 rounded-v2-md bg-v2-subtle px-v2-12 py-v2-4 text-v2-body-sm";
</script>

<template>
  <div class="space-y-v2-16">
    <div>
      <h3 class="mb-v2-8 text-v2-body-sm font-v2-strong">{{ t("volunteers.skills") }}</h3>
      <ul v-if="m.pending.skills.length" class="mb-v2-8 space-y-v2-8">
        <li v-for="s in m.pending.skills" :key="s.id" :class="row">
          <span class="flex-1 font-v2-strong">{{ s.name }}</span>
          <UiBadge>{{ t(`volunteers.proficiency.${s.proficiency}`) }}</UiBadge>
          <span v-if="s.years_experience !== null" class="text-v2-caption text-v2-muted">{{ t("volunteers.yearsShort", { n: s.years_experience }) }}</span>
          <UiIconButton size="sm" variant="danger" :label="t('common.removeItem', { name: s.name })" @click="m.remove('skills', s.id)">
            <Trash2 class="size-3.5" />
          </UiIconButton>
        </li>
      </ul>
      <div class="flex flex-wrap items-end gap-v2-8">
        <UiFormField :label="t('volunteers.skillName')" class="min-w-40 flex-1">
          <UiInput v-model="skill.name" data-testid="new-skill" @keydown.enter.prevent="m.addSkill()" />
        </UiFormField>
        <UiFormField :label="t('volunteers.proficiencyLabel')" class="w-40">
          <select v-model="skill.proficiency" class="ui-select">
            <option v-for="p in PROFICIENCIES" :key="p" :value="p">{{ t(`volunteers.proficiency.${p}`) }}</option>
          </select>
        </UiFormField>
        <UiFormField :label="t('volunteers.years')" class="w-24">
          <UiInput v-model.number="skill.years_experience" type="number" min="0" inputmode="numeric" />
        </UiFormField>
        <UiButton type="button" variant="outline" @click="m.addSkill()"><Plus class="size-3.5" /> {{ t("common.add") }}</UiButton>
      </div>
    </div>

    <div>
      <h3 class="mb-v2-8 text-v2-body-sm font-v2-strong">{{ t("volunteers.languages") }}</h3>
      <ul v-if="m.pending.languages.length" class="mb-v2-8 space-y-v2-8">
        <li v-for="l in m.pending.languages" :key="l.id" :class="row">
          <span class="flex-1 font-v2-strong">{{ l.language }}</span>
          <UiBadge>{{ t(`volunteers.langProficiency.${l.proficiency}`) }}</UiBadge>
          <span class="text-v2-caption text-v2-muted">{{ languageSkills(l) }}</span>
          <UiIconButton size="sm" variant="danger" :label="t('common.removeItem', { name: l.language })" @click="m.remove('languages', l.id)">
            <Trash2 class="size-3.5" />
          </UiIconButton>
        </li>
      </ul>
      <div class="flex flex-wrap items-end gap-v2-8">
        <UiFormField :label="t('volunteers.language')" class="min-w-40 flex-1">
          <UiInput v-model="lang.language" data-testid="new-language" @keydown.enter.prevent="m.addLanguage()" />
        </UiFormField>
        <UiFormField :label="t('volunteers.proficiencyLabel')" class="w-40">
          <select v-model="lang.proficiency" class="ui-select">
            <option v-for="p in LANG_LEVELS" :key="p" :value="p">{{ t(`volunteers.langProficiency.${p}`) }}</option>
          </select>
        </UiFormField>
        <UiButton type="button" variant="outline" @click="m.addLanguage()"><Plus class="size-3.5" /> {{ t("common.add") }}</UiButton>
      </div>
      <div class="mt-v2-8 flex flex-wrap gap-v2-16 text-v2-body-sm">
        <label class="inline-flex items-center gap-v2-4"><input v-model="lang.can_read" type="checkbox" /> {{ t("volunteers.canRead") }}</label>
        <label class="inline-flex items-center gap-v2-4"><input v-model="lang.can_write" type="checkbox" /> {{ t("volunteers.canWrite") }}</label>
        <label class="inline-flex items-center gap-v2-4"><input v-model="lang.can_speak" type="checkbox" /> {{ t("volunteers.canSpeak") }}</label>
      </div>
    </div>
    <p class="text-v2-caption text-v2-muted">{{ t("volunteers.draftsAutoAdded") }}</p>
  </div>
</template>
