<script setup lang="ts">
import { computed } from "vue";
import { RefreshCw } from "lucide-vue-next";
import type { SurveyOut } from "~/types/surveys";
import SurveyLocalizedInput from "~/components/surveys/SurveyLocalizedInput.vue";
import type { PickOption } from "~/composables/useSurveyPickers";
import type { SettingsForm } from "~/utils/surveys/settings";

/**
 * Who answers: staff inside the app (an audience of roles and teams; none = everyone), enumerators in the field
 * (assigned collectors) and anyone with the public link (consent text required; no photos or signatures).
 */
const props = defineProps<{ form: SettingsForm; survey: SurveyOut; roles: PickOption[]; teams: PickOption[]; members: PickOption[]; canManage: boolean }>();
const emit = defineEmits<{ regenerate: [] }>();
const { t } = useI18n();
const publicUrl = computed(() => (props.survey.public_token && typeof window !== "undefined" ? `${window.location.origin}/survey/${props.survey.public_token}` : ""));
const consentMissing = computed(() => props.form.public_enabled && !props.form.consent_text[props.survey.default_language]?.trim());
const box = "space-y-3 rounded-card border border-border bg-card p-4";
const check = "inline-flex min-h-10 items-center gap-2 text-sm";
</script>

<template>
  <div class="space-y-4" data-testid="survey-settings-modes">
    <section :class="box">
      <label :class="[check, 'font-semibold']"><input v-model="form.internal_enabled" type="checkbox" class="size-4 accent-primary-600" data-testid="mode-internal"> {{ t("surveys.settings.internal") }}</label>
      <p class="text-sm text-muted-foreground">{{ t("surveys.settings.internalHint") }}</p>
      <div v-if="form.internal_enabled" class="grid gap-4 sm:grid-cols-2">
        <div class="space-y-1.5">
          <p class="text-xs font-medium text-muted-foreground">{{ t("surveys.settings.audienceRoles") }}</p>
          <UiCheckboxGroup v-model="form.audience_role_ids" :options="roles" />
        </div>
        <div class="space-y-1.5">
          <p class="text-xs font-medium text-muted-foreground">{{ t("surveys.settings.audienceTeams") }}</p>
          <UiCheckboxGroup v-model="form.audience_team_ids" :options="teams" />
        </div>
        <p class="text-xs text-muted-foreground sm:col-span-2">{{ t("surveys.settings.audienceAll") }}</p>
      </div>
      <label v-if="form.internal_enabled" :class="check"><input v-model="form.anonymous" type="checkbox" class="size-4 accent-primary-600"> {{ t("surveys.settings.anonymous") }}</label>
    </section>

    <section :class="box">
      <label :class="[check, 'font-semibold']"><input v-model="form.field_enabled" type="checkbox" class="size-4 accent-primary-600" data-testid="mode-field"> {{ t("surveys.settings.field") }}</label>
      <p class="text-sm text-muted-foreground">{{ t("surveys.settings.fieldHint") }}</p>
      <div v-if="form.field_enabled" class="space-y-1.5">
        <p class="text-xs font-medium text-muted-foreground">{{ t("surveys.settings.collectors") }}</p>
        <UiCheckboxGroup v-if="canManage" v-model="form.collector_ids" :options="members" />
        <p v-else class="text-sm">{{ survey.collectors.map((c) => c.name).join(", ") || t("surveys.settings.noCollectors") }}</p>
        <label :class="check"><input v-model="form.link_beneficiary" type="checkbox" class="size-4 accent-primary-600"> {{ t("surveys.settings.linkBeneficiary") }}</label>
      </div>
    </section>

    <section :class="box">
      <label :class="[check, 'font-semibold']"><input v-model="form.public_enabled" type="checkbox" class="size-4 accent-primary-600" data-testid="mode-public"> {{ t("surveys.settings.public") }}</label>
      <p class="text-sm text-muted-foreground">{{ t("surveys.settings.publicHint") }}</p>
      <template v-if="form.public_enabled">
        <div v-if="publicUrl && survey.public_enabled" class="space-y-2">
          <PublicLinkCard :url="publicUrl" :title="t('surveys.settings.publicLink')" :download-name="`survey-${survey.id.slice(0, 8)}`" />
          <UiButton v-if="canManage" size="sm" variant="outline" type="button" data-testid="survey-regenerate" @click="emit('regenerate')">
            <RefreshCw class="size-4" aria-hidden="true" /> {{ t("surveys.settings.regenerate") }}
          </UiButton>
        </div>
        <p v-else class="text-sm text-muted-foreground">{{ t("surveys.settings.publicAfterSave") }}</p>
        <label :class="check"><input v-model="form.anonymous" type="checkbox" class="size-4 accent-primary-600"> {{ t("surveys.settings.anonymous") }}</label>
        <SurveyLocalizedInput v-model="form.consent_text" :label="t('surveys.settings.consentText')" multiline :maxlength="5000" required :error="consentMissing ? t('surveys.settings.consentMissing') : ''" />
      </template>
    </section>

    <label :class="check"><input v-model="form.one_response_per_person" type="checkbox" class="size-4 accent-primary-600"> {{ t("surveys.settings.onePerPerson") }}</label>
    <p class="-mt-3 text-xs text-muted-foreground">{{ t("surveys.settings.onePerPersonHint") }}</p>
  </div>
</template>
