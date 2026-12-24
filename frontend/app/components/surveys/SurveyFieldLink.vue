<script setup lang="ts">
import { computed, ref } from "vue";
import { MapPin, Search, UserRound, X } from "lucide-vue-next";
import type { CollectSurvey } from "~/types/surveys";
import { useBeneficiaryLookup } from "~/composables/useBeneficiaryLookup";
import { useSurveyChrome } from "~/composables/useSurveyChrome";

export interface FieldLink {
  beneficiary: { id: string; name: string; household_id: string | null } | null;
  location_label: string;
}

/**
 * Field collection extras before sending: an optional link to a registered person (online lookup, only for people
 * who may see the registry; offline it is added later from the response table)
 * and where the form was filled.
 */
const props = defineProps<{ survey: CollectSurvey; online: boolean }>();
const model = defineModel<FieldLink>({ required: true });
const st = useSurveyChrome();
const charity = useCharity();
const modules = useModules();
const query = ref("");
const lookup = useBeneficiaryLookup(query, { limit: 6 });
const canLookup = computed(() => props.survey.link_beneficiary && charity.hasPermission("beneficiaries.view") && modules.hasModule("beneficiaries"));

function pick(item: { id: string; full_name: string; household_id: string | null }) {
  model.value = { ...model.value, beneficiary: { id: item.id, name: item.full_name, household_id: item.household_id } };
  query.value = "";
}
</script>

<template>
  <section class="space-y-3 rounded-xl border border-border bg-surface-muted p-3.5" data-testid="survey-field-link">
    <template v-if="canLookup">
      <div v-if="model.beneficiary" class="flex items-center gap-2 rounded-lg bg-background px-3 py-2">
        <UserRound class="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
        <span class="min-w-0 flex-1 truncate text-sm font-medium">{{ model.beneficiary.name }}</span>
        <UiIconButton size="sm" :label="st('surveys.field.unlink')" @click="model = { ...model, beneficiary: null }"><X class="size-4" /></UiIconButton>
      </div>
      <div v-else-if="online" class="space-y-2">
        <label for="survey-person-search" class="block text-sm font-medium">{{ st("surveys.field.person") }}</label>
        <div class="relative">
          <Search class="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
          <input id="survey-person-search" v-model="query" type="search" autocomplete="off" class="h-12 w-full rounded-xl border border-input bg-background pe-3 ps-9 text-base" :placeholder="st('surveys.field.personPlaceholder')" @focus="lookup.search()">
        </div>
        <ul v-if="query && lookup.results.value.length" class="divide-y divide-border rounded-lg border border-border bg-background">
          <li v-for="item in lookup.results.value" :key="item.id">
            <button type="button" class="flex min-h-11 w-full items-center gap-2 px-3 py-2 text-start text-sm hover:bg-muted" @click="pick(item)">
              <span class="min-w-0 flex-1 truncate font-medium">{{ item.full_name }}</span>
              <span class="text-muted-foreground" dir="ltr">{{ item.code }}</span>
            </button>
          </li>
        </ul>
      </div>
      <p v-else class="text-sm text-muted-foreground" data-testid="survey-link-later">{{ st("surveys.field.linkLater") }}</p>
    </template>

    <div class="space-y-1.5">
      <label for="survey-location" class="flex items-center gap-1.5 text-sm font-medium"><MapPin class="size-4 text-muted-foreground" aria-hidden="true" /> {{ st("surveys.field.location") }}</label>
      <input id="survey-location" v-model="model.location_label" type="text" maxlength="120" class="h-12 w-full rounded-xl border border-input bg-background px-3 text-base" :placeholder="st('surveys.field.locationPlaceholder')">
    </div>
  </section>
</template>
