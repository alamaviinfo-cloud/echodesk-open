<script setup lang="ts">
import { Calendar, Contact, FileText, Heart, IdCard, MapPin, MessageSquareQuote, Shield, Wrench } from "lucide-vue-next";
import type { Team, Volunteer, VolunteerRole } from "~/types";
import type { FieldSaver } from "~/composables/useRecordFieldSave";
import PrivateFileLink from "~/components/uploads/PrivateFileLink.vue";
import VolunteerProfileFacts from "~/components/volunteers/VolunteerProfileFacts.vue";

const props = defineProps<{
  charityId: string;
  volunteer: Volunteer;
  canEdit: boolean;
  roles: VolunteerRole[];
  teams: Team[];
  /** Saves one fact in place (the page's `useRecordFieldSave`); without it the facts are read-only. */
  saveField?: FieldSaver;
}>();

const emit = defineEmits<{ updated: [volunteer: Volunteer] }>();

const { t, te } = useI18n();
const fmt = useFormat();
const api = useApi();

/**
 * Certification and document links are per-viewer `/private-files/…` links that end after 15–30 minutes (never
 * stored by the page): the volunteer is read again for a fresh one when an older link is clicked. A document
 * link comes back "" for people without document rights; those rows are shown without a link.
 */
async function freshVolunteer(): Promise<Volunteer> {
  const fresh = await api.get<Volunteer>(`/charities/${props.charityId}/volunteers/${props.volunteer.id}`);
  emit("updated", fresh);
  return fresh;
}
const freshCertificationLink = async (id: string) => (await freshVolunteer()).certifications.find((c) => c.id === id)?.document_url || null;
const freshDocumentLink = async (id: string) => (await freshVolunteer()).documents.find((d) => d.id === id)?.file_url || null;

const dayNames = computed(() => [0, 1, 2, 3, 4, 5, 6].map((i) => t(`volunteers.dayName.${i}`)));

const freqLabel = computed(() => {
  const freq = props.volunteer.availability_frequency;
  if (!freq) return "—";
  const key = `volunteers.freq.${freq}`;
  return te(key) ? t(key) : freq;
});

const hoursLabel = computed(() => {
  const { hours_per_week_min: min, hours_per_week_max: max } = props.volunteer;
  if (min == null && max == null) return "—";
  return t("volunteers.hoursPerWeekRange", { min: min ?? "?", max: max ?? "?" });
});

/** Interest tags are free text; known suggestion keys get their translated label. */
function interestLabel(value: string): string {
  const key = `volunteers.interest.${value}`;
  return te(key) ? t(key) : value;
}

function timeLabel(value: string): string {
  return value.slice(0, 5);
}
</script>

<template>
  <div class="space-y-4">
    <!-- Two independent columns: a short card (address, interests) no longer stretches to its row neighbour. -->
    <div class="grid grid-cols-1 items-start gap-4 lg:grid-cols-3">
      <div class="space-y-4 lg:col-span-2">
        <!-- Personal -->
        <UiCard class="space-y-3 p-5">
          <h2 class="flex items-center gap-2 font-semibold">
            <IdCard class="size-4 text-primary-500" aria-hidden="true" />
            {{ t("volunteers.step.personal") }}
          </h2>
          <VolunteerProfileFacts :volunteer="volunteer" section="personal" :can-edit="canEdit" :save-field="saveField" />
        </UiCard>

        <!-- Address -->
        <UiCard class="space-y-3 p-5">
          <h2 class="flex items-center gap-2 font-semibold">
            <MapPin class="size-4 text-emerald-500" aria-hidden="true" />
            {{ t("volunteers.step.address") }}
          </h2>
          <VolunteerProfileFacts :volunteer="volunteer" section="address" :can-edit="canEdit" :save-field="saveField" />
        </UiCard>

        <!-- Skills & languages -->
        <UiCard class="space-y-3 p-5">
          <h2 class="flex items-center gap-2 font-semibold">
            <Wrench class="size-4 text-sky-500" aria-hidden="true" />
            {{ t("volunteers.skillsAndLanguages") }}
          </h2>
          <div v-if="volunteer.skills.length" class="flex flex-wrap gap-2">
            <UiBadge v-for="s in volunteer.skills" :key="s.id">
              {{ s.name }} · {{ t(`volunteers.proficiency.${s.proficiency}`) }}
            </UiBadge>
          </div>
          <p v-else class="text-sm text-muted-foreground">—</p>
          <div v-if="volunteer.languages.length" class="flex flex-wrap gap-2 border-t pt-3">
            <UiBadge v-for="l in volunteer.languages" :key="l.id">
              {{ l.language }} · {{ t(`volunteers.langProficiency.${l.proficiency}`) }}
            </UiBadge>
          </div>
        </UiCard>

        <VolunteerPossibleRoles
          :charity-id="charityId"
          :volunteer="volunteer"
          :can-edit="canEdit"
          :roles="roles"
          @updated="emit('updated', $event)"
        />
      </div>
      <div class="space-y-4">
        <!-- Emergency contact -->
        <UiCard class="space-y-3 p-5">
          <h2 class="flex items-center gap-2 font-semibold">
            <Shield class="size-4 text-rose-500" aria-hidden="true" />
            {{ t("volunteers.step.emergency") }}
          </h2>
          <VolunteerProfileFacts :volunteer="volunteer" section="emergency" :can-edit="canEdit" :save-field="saveField" />
        </UiCard>

        <!-- Availability -->
        <UiCard class="space-y-3 p-5">
          <h2 class="flex items-center gap-2 font-semibold">
            <Calendar class="size-4 text-amber-500" aria-hidden="true" />
            {{ t("volunteers.step.availability") }}
          </h2>
          <dl class="space-y-2 text-sm">
            <div>
              <dt class="text-xs text-muted-foreground">{{ t("volunteers.frequency") }}</dt>
              <dd>{{ freqLabel }}</dd>
            </div>
            <div>
              <dt class="text-xs text-muted-foreground">{{ t("volunteers.hours") }}</dt>
              <dd>{{ hoursLabel }}</dd>
            </div>
            <div>
              <dt class="text-xs text-muted-foreground">{{ t("volunteers.willingToTravel") }}</dt>
              <dd>{{ volunteer.willing_to_travel ? t("common.yes") : t("common.no") }}</dd>
            </div>
          </dl>
          <div v-if="volunteer.availability_slots.length" class="border-t pt-3">
            <p class="mb-1 text-xs font-medium uppercase tracking-wider text-muted-foreground">
              {{ t("volunteers.detailedSlots") }}
            </p>
            <ul class="space-y-0.5 text-sm">
              <li v-for="slot in volunteer.availability_slots" :key="slot.id">
                {{ dayNames[slot.day_of_week] }} · {{ timeLabel(slot.start_time) }} – {{ timeLabel(slot.end_time) }}
              </li>
            </ul>
          </div>
        </UiCard>

        <!-- Interests -->
        <UiCard class="space-y-3 p-5">
          <h2 class="flex items-center gap-2 font-semibold">
            <Heart class="size-4 text-pink-500" aria-hidden="true" />
            {{ t("volunteers.interestsLabel") }}
          </h2>
          <div v-if="volunteer.interests.length" class="flex flex-wrap gap-1.5">
            <UiBadge v-for="i in volunteer.interests" :key="i">{{ interestLabel(i) }}</UiBadge>
          </div>
          <p v-else class="text-sm text-muted-foreground">—</p>
        </UiCard>

        <VolunteerPotentialTeams
          :charity-id="charityId"
          :volunteer="volunteer"
          :can-edit="canEdit"
          :teams="teams"
          @updated="emit('updated', $event)"
        />
      </div>
    </div>

    <!-- Motivation -->
    <UiCard class="space-y-3 p-5">
      <h2 class="flex items-center gap-2 font-semibold">
        <MessageSquareQuote class="size-4 text-primary-500" aria-hidden="true" />
        {{ t("volunteers.motivation") }}
      </h2>
      <p class="whitespace-pre-line text-sm">{{ volunteer.motivation || "—" }}</p>
      <div v-if="volunteer.previous_experience" class="border-t pt-3">
        <p class="mb-1 text-xs font-medium uppercase tracking-wider text-muted-foreground">
          {{ t("volunteers.previousExperience") }}
        </p>
        <p class="whitespace-pre-line text-sm">{{ volunteer.previous_experience }}</p>
      </div>
    </UiCard>

    <!-- Certifications & docs -->
    <UiCard v-if="volunteer.certifications.length || volunteer.documents.length" class="space-y-3 p-5">
      <h2 class="flex items-center gap-2 font-semibold">
        <FileText class="size-4 text-violet-500" aria-hidden="true" />
        {{ t("volunteers.certificationsAndDocuments") }}
      </h2>
      <ul class="space-y-1.5 text-sm">
        <li v-for="c in volunteer.certifications" :key="c.id" class="flex flex-wrap items-center gap-2">
          <span class="font-medium">{{ c.name }}</span>
          <span class="text-xs text-muted-foreground">{{ c.issuing_organization }}</span>
          <span v-if="c.expiry_date" class="text-xs text-muted-foreground">
            {{ t("volunteers.validUntil", { date: fmt.date(c.expiry_date) }) }}
          </span>
          <PrivateFileLink
            v-if="c.document_url"
            :href="c.document_url"
            :refresh="() => freshCertificationLink(c.id)"
            class="ml-auto text-xs text-primary-700 underline"
            data-testid="certification-link"
          >
            {{ t("common.view") }}
          </PrivateFileLink>
        </li>
        <li v-for="d in volunteer.documents" :key="d.id" class="flex items-center gap-2">
          <UiBadge>{{ t(`volunteers.docCategory.${d.category}`) }}</UiBadge>
          <PrivateFileLink v-if="d.file_url" :href="d.file_url" :refresh="() => freshDocumentLink(d.id)" class="truncate underline" data-testid="document-link">
            {{ d.description || t(`volunteers.docCategory.${d.category}`) }}
          </PrivateFileLink>
          <span v-else class="truncate" data-testid="document-nolink">{{ d.description || t(`volunteers.docCategory.${d.category}`) }}</span>
        </li>
      </ul>
    </UiCard>

    <!-- References -->
    <UiCard v-if="volunteer.references.length" class="space-y-3 p-5">
      <h2 class="flex items-center gap-2 font-semibold">
        <Contact class="size-4 text-slate-500" aria-hidden="true" />
        {{ t("volunteers.references") }}
      </h2>
      <ul class="space-y-2 text-sm">
        <li v-for="r in volunteer.references" :key="r.id">
          <span class="font-medium">{{ r.name }}</span>
          <span class="text-muted-foreground"> · {{ r.relation }} · {{ r.email || r.phone }}</span>
        </li>
      </ul>
    </UiCard>
  </div>
</template>
