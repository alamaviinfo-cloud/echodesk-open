<script setup lang="ts">
import { Plus, Trash2 } from "lucide-vue-next";
import type { VolunteerNewModel } from "~/composables/useVolunteerNewForm";
import VolunteerNewSkills from "~/components/volunteers/new/VolunteerNewSkills.vue";

/** The new volunteer's "Uygunluk ve beceriler" section: when they can help, weekly slots, skills and languages. */
const props = defineProps<{ model: VolunteerNewModel }>();

const { t } = useI18n();
const m = props.model;
const f = m.form;
const FREQUENCIES = ["flexible", "weekdays", "weekends", "evenings", "one_time", "event_based"] as const;
const dayLabel = (day: number) => t(`volunteers.dayName.${day}`);
const time = (value: string) => value.slice(0, 5);
</script>

<template>
  <UiSection :title="t('volunteers.formSections.availability')">
    <div class="space-y-v2-16">
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('volunteers.frequency')">
          <select v-model="f.availability_frequency" class="ui-select">
            <option value="">—</option>
            <option v-for="q in FREQUENCIES" :key="q" :value="q">{{ t(`volunteers.freq.${q}`) }}</option>
          </select>
        </UiFormField>
        <UiFormField :label="t('volunteers.earliestStart')">
          <UiInput v-model="f.earliest_start_date" type="date" />
        </UiFormField>
        <UiFormField :label="t('volunteers.hoursMin')">
          <UiInput v-model.number="f.hours_per_week_min" type="number" min="0" inputmode="numeric" />
        </UiFormField>
        <UiFormField :label="t('volunteers.hoursMax')" :error="m.fieldError('hours_per_week_max')">
          <UiInput v-model.number="f.hours_per_week_max" type="number" min="0" inputmode="numeric" data-testid="new-hours-max" />
        </UiFormField>
        <UiFormField :label="t('volunteers.commitmentMonths')">
          <UiInput v-model.number="f.commitment_months" type="number" min="0" inputmode="numeric" />
        </UiFormField>
        <UiFormField :label="t('volunteers.travelRadius')">
          <UiInput v-model.number="f.travel_radius_km" type="number" min="0" inputmode="numeric" />
        </UiFormField>
      </div>
      <label class="inline-flex items-center gap-v2-8 text-v2-body-sm">
        <input v-model="f.willing_to_travel" type="checkbox" class="rounded-v2-sm border-input" />
        {{ t("volunteers.willingToTravel") }}
      </label>

      <div>
        <h3 class="mb-v2-8 text-v2-body-sm font-v2-strong">{{ t("volunteers.detailedSlots") }}</h3>
        <ul v-if="m.pending.availability.length" class="mb-v2-8 space-y-v2-8">
          <li v-for="slot in m.pending.availability" :key="slot.id" class="flex items-center gap-v2-8 rounded-v2-md bg-v2-subtle px-v2-12 py-v2-4 text-v2-body-sm">
            <span class="font-v2-strong">{{ dayLabel(slot.day_of_week) }}</span>
            <span>{{ time(slot.start_time) }} – {{ time(slot.end_time) }}</span>
            <UiIconButton size="sm" variant="danger" class="ms-auto" :label="t('common.removeItem', { name: `${dayLabel(slot.day_of_week)} ${time(slot.start_time)}` })" @click="m.remove('availability', slot.id)">
              <Trash2 class="size-3.5" />
            </UiIconButton>
          </li>
        </ul>
        <div class="flex flex-wrap items-end gap-v2-8">
          <UiFormField :label="t('volunteers.day')" class="min-w-32 flex-1">
            <select v-model.number="m.slotDraft.day_of_week" class="ui-select">
              <option v-for="d in 7" :key="d" :value="d - 1">{{ dayLabel(d - 1) }}</option>
            </select>
          </UiFormField>
          <UiFormField :label="t('volunteers.startTime')" class="w-32">
            <UiInput v-model="m.slotDraft.start_time" type="time" />
          </UiFormField>
          <UiFormField :label="t('volunteers.endTime')" class="w-32">
            <UiInput v-model="m.slotDraft.end_time" type="time" />
          </UiFormField>
          <UiButton type="button" variant="outline" data-testid="new-add-slot" @click="m.addSlot()">
            <Plus class="size-3.5" /> {{ t("common.add") }}
          </UiButton>
        </div>
      </div>

      <VolunteerNewSkills :model="model" />
    </div>
  </UiSection>
</template>
