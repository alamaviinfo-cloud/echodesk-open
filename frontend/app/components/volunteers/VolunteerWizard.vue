<script setup lang="ts">
import { nextTick, onMounted } from "vue";
import { AlertTriangle, Check, ChevronLeft, ChevronRight, Plus, Trash2 } from "lucide-vue-next";
import type { Volunteer } from "~/types";
import PrivateFileLink from "~/components/uploads/PrivateFileLink.vue";
import type { VolunteerConsentState } from "~/components/volunteers/VolunteerConsents.vue";
import { useConflictSave } from "~/composables/useConflictSave";
import { isUnderMinimumAge, latestAdultBirthDate, UNDER_MINIMUM_AGE } from "~/utils/volunteerAge";

// Edits an existing volunteer; a new one is added on /volunteers/new.
const props = defineProps<{
  charityId: string;
  volunteer: Volunteer;
  open: boolean;
}>();

const emit = defineEmits<{ close: []; saved: [volunteer: Volunteer] }>();

const { t } = useI18n();
const fmt = useFormat();
const api = useApi();
const toast = useToast();
const charity = useCharity();
const conflict = useConflictSave();
/** The version of the volunteer the wizard was opened with (moves forward only with our own saves). */
const openedVersion = ref<string | null>(null);

const canViewSensitive = computed(() => charity.hasPermission("volunteers.view_sensitive"));
const canViewDob = computed(() => canViewSensitive.value || charity.hasPermission("volunteers.verify_dob"));

const stepGroups = computed<Array<{ label: string; sections: string[] }>>(() => [
  { label: t("volunteers.stepGroup.identity"), sections: ["personal"] },
  { label: t("volunteers.stepGroup.addressEmergency"), sections: ["address", "emergency"] },
  { label: t("volunteers.stepGroup.availabilitySkills"), sections: ["availability", "skillsLanguages"] },
  { label: t("volunteers.stepGroup.certsInterests"), sections: ["certifications", "interests"] },
  { label: t("volunteers.stepGroup.healthBackground"), sections: ["health", "backgroundReferences"] },
  { label: t("volunteers.step.motivationAgreements"), sections: ["motivationAgreements"] },
]);

const steps = computed(() => stepGroups.value.map((g) => g.label));
const activeSections = computed(() => stepGroups.value[currentStep.value]?.sections ?? []);

const root = ref<HTMLElement | null>(null);
const stepper = ref<{ focusHeading: () => void } | null>(null);
const currentStep = ref(0);
const saving = ref(false);
/** The server's copy of the volunteer: sub-items, photo and documents are saved to it right away. */
const stored = ref<Volunteer>(props.volunteer);

/** Document links are per-viewer and expire after 15–30 minutes (and are "" without document rights): read again for a fresh one. */
async function freshDocumentLink(documentId: string): Promise<string | null> {
  const fresh = await api.get<Volunteer>(`/charities/${props.charityId}/volunteers/${stored.value.id}`);
  stored.value = fresh;
  return fresh.documents.find((d) => d.id === documentId)?.file_url || null;
}
const photoFile = ref<File | null>(null);
const documentDraft = reactive({ category: "resume", description: "", file: null as File | null });

function emptyForm() {
  return {
    first_name: "",
    last_name: "",
    email: "",
    phone: "",
    date_of_birth: "",
    gender: "",
    nationality: "",
    national_id_number: "",
    address_line1: "",
    address_line2: "",
    city: "",
    state: "",
    postcode: "",
    country: "",
    emergency_contact_name: "",
    emergency_contact_relation: "",
    emergency_contact_phone: "",
    emergency_contact_email: "",
    availability_frequency: "",
    hours_per_week_min: null as number | null,
    hours_per_week_max: null as number | null,
    willing_to_travel: false,
    travel_radius_km: null as number | null,
    earliest_start_date: "",
    commitment_months: null as number | null,
    allergies: "",
    medical_conditions: "",
    accessibility_needs: "",
    dietary_restrictions: "",
    background_check_status: "not_required",
    background_check_consent: false,
    motivation: "",
    previous_experience: "",
    interests: [] as string[],
    notes_internal: "",
    agreed_code_of_conduct: false,
    agreed_data_privacy: false,
    agreed_photo_release: false,
    agreed_terms: false,
    consent_channel: "",
    volunteer_type: "continuous",
  };
}

const form = reactive(emptyForm());

const skillDraft = reactive({ name: "", proficiency: "beginner", years_experience: null as number | null });
const languageDraft = reactive({
  language: "",
  proficiency: "conversational",
  can_read: true,
  can_write: true,
  can_speak: true,
});
const certDraft = reactive({ name: "", issuing_organization: "", issue_date: "", expiry_date: "" });
const availDraft = reactive({ day_of_week: 0, start_time: "09:00", end_time: "17:00" });
const referenceDraft = reactive({
  name: "",
  relation: "",
  phone: "",
  email: "",
  years_known: null as number | null,
  notes: "",
});

function hydrateFromVolunteer(v: Volunteer) {
  Object.assign(form, {
    first_name: v.first_name,
    last_name: v.last_name,
    email: v.email,
    phone: v.phone,
    date_of_birth: v.date_of_birth ?? "",
    gender: v.gender,
    nationality: v.nationality,
    national_id_number: v.national_id_number,
    address_line1: v.address_line1,
    address_line2: v.address_line2,
    city: v.city,
    state: v.state,
    postcode: v.postcode,
    country: v.country,
    emergency_contact_name: v.emergency_contact_name,
    emergency_contact_relation: v.emergency_contact_relation,
    emergency_contact_phone: v.emergency_contact_phone,
    emergency_contact_email: v.emergency_contact_email,
    availability_frequency: v.availability_frequency,
    hours_per_week_min: v.hours_per_week_min,
    hours_per_week_max: v.hours_per_week_max,
    willing_to_travel: v.willing_to_travel,
    travel_radius_km: v.travel_radius_km,
    earliest_start_date: v.earliest_start_date ?? "",
    commitment_months: v.commitment_months,
    allergies: v.allergies,
    medical_conditions: v.medical_conditions,
    accessibility_needs: v.accessibility_needs,
    dietary_restrictions: v.dietary_restrictions,
    background_check_status: v.background_check_status,
    background_check_consent: !!v.background_check_consent_at,
    motivation: v.motivation,
    previous_experience: v.previous_experience,
    interests: v.interests || [],
    notes_internal: v.notes_internal,
    agreed_code_of_conduct: !!v.agreed_code_of_conduct_at,
    agreed_data_privacy: !!v.agreed_data_privacy_at,
    agreed_photo_release: !!v.agreed_photo_release_at,
    agreed_terms: !!v.agreed_terms_at,
    consent_channel: v.consent_channel ?? "",
    volunteer_type: v.volunteer_type || "continuous",
  });
  stored.value = v;
  openedVersion.value = v.updated_at ?? null;
}

const SENSITIVE_FIELDS = [
  "national_id_number", "allergies", "medical_conditions", "accessibility_needs", "dietary_restrictions", "notes_internal",
] as const;

function start() {
  currentStep.value = 0;
  attemptedSteps.value = [];
  refusedDob.value = "";
  photoFile.value = null;
  Object.assign(documentDraft, { category: "resume", description: "", file: null });
  Object.assign(skillDraft, { name: "", proficiency: "beginner", years_experience: null });
  Object.assign(languageDraft, { language: "", proficiency: "conversational", can_read: true, can_write: true, can_speak: true });
  Object.assign(certDraft, { name: "", issuing_organization: "", issue_date: "", expiry_date: "" });
  Object.assign(referenceDraft, { name: "", relation: "", phone: "", email: "", years_known: null, notes: "" });
  hydrateFromVolunteer(props.volunteer);
}
watch(() => props.open, (open) => { if (open) start(); });
// The page mounts the wizard with its first opening (its code loads then).
onMounted(() => { if (props.open) start(); });

const consents = computed<VolunteerConsentState>({
  get: () => ({
    agreed_code_of_conduct: form.agreed_code_of_conduct,
    agreed_data_privacy: form.agreed_data_privacy,
    agreed_photo_release: form.agreed_photo_release,
    agreed_terms: form.agreed_terms,
    consent_channel: form.consent_channel,
  }),
  set: (value) => Object.assign(form, value),
});

const allRequiredAgreementsAccepted = computed(() =>
  form.agreed_code_of_conduct && form.agreed_data_privacy && form.agreed_terms,
);

// ── Per-step validation ──
// Errors are computed live; a step's errors show once the user tried to leave it.

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const attemptedSteps = ref<number[]>([]);

function isEmail(value: string): boolean {
  return EMAIL_RE.test(value.trim());
}

// Nobody under 18 becomes a volunteer. The server checks a new or changed date of birth only,
// so a saved record keeps its stored one; a date the server refused stays marked until it is changed.
const maxBirthDate = latestAdultBirthDate();
const refusedDob = ref("");

function dobUnderMinimumAge(): boolean {
  const dob = form.date_of_birth;
  if (!dob) return false;
  if (dob === refusedDob.value) return true;
  if (dob === (stored.value.date_of_birth ?? "")) return false;
  return isUnderMinimumAge(dob);
}

function sectionErrors(section: string): Record<string, string> {
  const e: Record<string, string> = {};
  if (section === "personal") {
    if (!form.first_name.trim()) e.first_name = t("volunteers.errors.firstNameRequired");
    if (!form.last_name.trim()) e.last_name = t("volunteers.errors.lastNameRequired");
    if (!form.email.trim()) e.email = t("volunteers.errors.emailRequired");
    else if (!isEmail(form.email)) e.email = t("volunteers.errors.emailInvalid");
    if (dobUnderMinimumAge()) e.date_of_birth = t("volunteers.errors.underMinimumAge");
  } else if (section === "emergency") {
    if (form.emergency_contact_email.trim() && !isEmail(form.emergency_contact_email)) {
      e.emergency_contact_email = t("volunteers.errors.emailInvalid");
    }
  } else if (section === "availability") {
    const { hours_per_week_min: min, hours_per_week_max: max } = form;
    if (min != null && max != null && min > max) e.hours_per_week_max = t("volunteers.errors.hoursRange");
  } else if (section === "backgroundReferences") {
    if (referenceDraft.email.trim() && !isEmail(referenceDraft.email)) e.reference_email = t("volunteers.errors.emailInvalid");
  }
  // Missing consents only warn: edits must stay possible for applicants added without them (quick add).
  return e;
}

const stepErrors = computed(() =>
  stepGroups.value.map((group) => Object.assign({}, ...group.sections.map(sectionErrors)) as Record<string, string>),
);

const invalidSteps = computed(() =>
  attemptedSteps.value.filter((i) => Object.keys(stepErrors.value[i] ?? {}).length > 0),
);

function fieldError(field: string): string {
  for (const i of attemptedSteps.value) {
    const message = stepErrors.value[i]?.[field];
    if (message) return message;
  }
  return "";
}

function validateStep(step: number): boolean {
  if (!attemptedSteps.value.includes(step)) attemptedSteps.value = [...attemptedSteps.value, step];
  return Object.keys(stepErrors.value[step] ?? {}).length === 0;
}

const isLastStep = computed(() => currentStep.value === steps.value.length - 1);

async function setStep(step: number) {
  currentStep.value = step;
  await nextTick();
  // The modal body scrolls; a new step should start at its top.
  root.value?.closest<HTMLElement>(".overflow-y-auto")?.scrollTo?.({ top: 0 });
  stepper.value?.focusHeading();
}

/** Puts the cursor in the first field with an error so it can be fixed right away. */
async function focusFirstError() {
  await nextTick();
  root.value?.querySelector<HTMLElement>("[aria-invalid='true']")?.focus();
}

/** Moving forward validates every step being left behind; going back is always allowed. */
async function goToStep(target: number) {
  if (target === currentStep.value) return;
  for (let i = currentStep.value; i < target; i++) {
    if (!validateStep(i)) {
      if (i !== currentStep.value) await setStep(i);
      await focusFirstError();
      return;
    }
  }
  await setStep(target);
}

function next() {
  return goToStep(currentStep.value + 1);
}

function prev() {
  if (currentStep.value > 0) return setStep(currentStep.value - 1);
}

// Without volunteers.view_sensitive / verify_dob the server sends hidden fields blank/null;
// omitting them prevents blindly erasing values this viewer cannot see.
function buildPayload(): Record<string, unknown> {
  const payload: Record<string, unknown> = {
    ...form,
    first_name: form.first_name.trim(),
    last_name: form.last_name.trim(),
    email: form.email.trim(),
    date_of_birth: form.date_of_birth || null,
    earliest_start_date: form.earliest_start_date || null,
  };
  if (!canViewDob.value) {
    delete payload.date_of_birth;
  }
  if (!canViewSensitive.value) {
    for (const key of SENSITIVE_FIELDS) delete payload[key];
  }
  return payload;
}

/** `null` when the save stopped at a newer version saved by someone else (reloaded, or the question closed). */
async function persistVolunteer(): Promise<Volunteer | null> {
  const url = `/charities/${props.charityId}/volunteers/${stored.value.id}`;
  const body = buildPayload();
  // Sent with the version the wizard was opened with; a newer save by someone else asks first.
  const outcome = await conflict.save(
    openedVersion.value,
    (headers) => api.patch<Volunteer>(url, body, headers),
    async () => {
      emit("saved", await api.get<Volunteer>(url));
      toast.success(t("conflictSave.reloaded"));
    },
  );
  if (outcome.status !== "saved") return null;
  openedVersion.value = outcome.value.updated_at ?? null;
  return outcome.value;
}

async function uploadPhoto(volunteerId: string) {
  if (!photoFile.value) return null;
  const fd = new FormData();
  fd.append("file", photoFile.value);
  return await api.postFile<Volunteer>(`/charities/${props.charityId}/volunteers/${volunteerId}/photo`, fd);
}

async function uploadDocument(volunteerId: string) {
  if (!documentDraft.file) return null;
  const fd = new FormData();
  fd.append("file", documentDraft.file);
  fd.append("category", documentDraft.category);
  fd.append("description", documentDraft.description);
  return await api.postFile<Volunteer>(`/charities/${props.charityId}/volunteers/${volunteerId}/documents`, fd);
}

async function postSubItem(volunteerId: string, kind: string, payload: Record<string, unknown>) {
  return await api.post<Volunteer>(`/charities/${props.charityId}/volunteers/${volunteerId}/${kind}`, payload);
}

/**
 * Values typed into a sub-item row but never confirmed with "Add" would be
 * silently lost; add them as if the user had pressed the button.
 */
async function addTypedDrafts(): Promise<boolean> {
  if (skillDraft.name.trim() && !(await addSkill())) return false;
  if (languageDraft.language.trim() && !(await addLanguage())) return false;
  if (certDraft.name.trim() && !(await addCertification())) return false;
  if (referenceDraft.name.trim() && !(await addReference())) return false;
  return true;
}

async function submit() {
  if (saving.value) return;
  const firstInvalid = stepGroups.value.findIndex((_, i) => !validateStep(i));
  if (firstInvalid >= 0) {
    if (firstInvalid !== currentStep.value) await setStep(firstInvalid);
    await focusFirstError();
    return;
  }
  saving.value = true;
  try {
    if (!(await addTypedDrafts())) return;
    const persisted = await persistVolunteer();
    if (!persisted) return;
    let volunteer = persisted;
    stored.value = volunteer;
    if (photoFile.value) volunteer = (await uploadPhoto(volunteer.id)) ?? volunteer;
    if (documentDraft.file) volunteer = (await uploadDocument(volunteer.id)) ?? volunteer;
    toast.success(t("volunteers.saved"));
    emit("saved", volunteer);
  } catch (err) {
    if (!(await showRefusedDob(err))) toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}

/** The server refused the date of birth (under 18): mark the field on the first step and go there. */
async function showRefusedDob(err: unknown): Promise<boolean> {
  const { status, detail } = (err ?? {}) as { status?: number; detail?: unknown };
  if (status !== 400 || detail !== UNDER_MINIMUM_AGE) return false;
  refusedDob.value = form.date_of_birth;
  const step = stepGroups.value.findIndex((group) => group.sections.includes("personal"));
  validateStep(step);
  if (step !== currentStep.value) await setStep(step);
  await focusFirstError();
  return true;
}

// Sub-resource quick-adds are saved right away.
async function addSubItem(kind: string, payload: Record<string, unknown>): Promise<boolean> {
  try {
    stored.value = await postSubItem(stored.value.id, kind, payload);
    return true;
  } catch (err) {
    toast.error(api.resolveError(err));
    return false;
  }
}

async function addSkill(): Promise<boolean> {
  if (!skillDraft.name.trim()) return true;
  const ok = await addSubItem("skills", { ...skillDraft, name: skillDraft.name.trim() });
  if (ok) Object.assign(skillDraft, { name: "", years_experience: null });
  return ok;
}

async function addLanguage(): Promise<boolean> {
  if (!languageDraft.language.trim()) return true;
  const ok = await addSubItem("languages", { ...languageDraft, language: languageDraft.language.trim() });
  if (ok) languageDraft.language = "";
  return ok;
}

async function addCertification(): Promise<boolean> {
  if (!certDraft.name.trim()) return true;
  const payload = { ...certDraft, name: certDraft.name.trim(), issue_date: certDraft.issue_date || null, expiry_date: certDraft.expiry_date || null };
  const ok = await addSubItem("certifications", payload);
  if (ok) Object.assign(certDraft, { name: "", issuing_organization: "", issue_date: "", expiry_date: "" });
  return ok;
}

async function addAvailabilitySlot(): Promise<boolean> {
  return addSubItem("availability", {
    day_of_week: Number(availDraft.day_of_week),
    start_time: `${availDraft.start_time}:00`,
    end_time: `${availDraft.end_time}:00`,
  });
}

async function addReference(): Promise<boolean> {
  if (!referenceDraft.name.trim()) return true;
  if (referenceDraft.email.trim() && !isEmail(referenceDraft.email)) {
    toast.error(t("volunteers.errors.referenceEmailInvalid"));
    return false;
  }
  const ok = await addSubItem("references", { ...referenceDraft, name: referenceDraft.name.trim() });
  if (ok) Object.assign(referenceDraft, { name: "", relation: "", phone: "", email: "", years_known: null, notes: "" });
  return ok;
}

async function deleteSub(kind: string, id: string) {
  try {
    stored.value = await api.delete<Volunteer>(`/charities/${props.charityId}/volunteers/${stored.value.id}/${kind}/${id}`);
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

function dayLabel(day: number): string {
  return t(`volunteers.dayName.${day}`);
}

function timeLabel(value: string): string {
  return value.slice(0, 5);
}

function languageSkills(l: { can_read: boolean; can_write: boolean; can_speak: boolean }): string {
  return [
    l.can_read && t("volunteers.canRead"),
    l.can_write && t("volunteers.canWrite"),
    l.can_speak && t("volunteers.canSpeak"),
  ].filter(Boolean).join(", ");
}

const INTEREST_SUGGESTIONS = [
  "education",
  "healthcare",
  "logistics",
  "translation",
  "events",
  "outreach",
  "childcare",
  "elderly_care",
];

// Interests are free-text tags, so suggestions are added in the UI language.
const interestSuggestions = computed(() =>
  INTEREST_SUGGESTIONS.map((key) => t(`volunteers.interest.${key}`)).filter((label) => !form.interests.includes(label)),
);

function addInterest(label: string) {
  if (!form.interests.includes(label)) form.interests = [...form.interests, label];
}
</script>

<template>
  <UiModal :open="open" :title="t('volunteers.wizardTitle')" size="lg" persistent @close="emit('close')">
    <div ref="root" class="space-y-5">
      <VolunteerWizardStepper ref="stepper" :steps="steps" :current="currentStep" :invalid="invalidSteps" @select="goToStep" />

      <!-- Personal -->
      <div v-show="activeSections.includes('personal')" class="space-y-4">
        <div class="grid grid-cols-1 gap-3 md:grid-cols-2">
          <UiFormField :label="t('volunteers.firstName')" required :error="fieldError('first_name')">
            <UiInput v-model="form.first_name" autocomplete="given-name" data-testid="wizard-first-name" />
          </UiFormField>
          <UiFormField :label="t('volunteers.lastName')" required :error="fieldError('last_name')">
            <UiInput v-model="form.last_name" autocomplete="family-name" data-testid="wizard-last-name" />
          </UiFormField>
          <UiFormField :label="t('volunteers.email')" required :error="fieldError('email')">
            <UiInput v-model="form.email" type="email" autocomplete="email" data-testid="wizard-email" />
          </UiFormField>
          <UiFormField :label="t('volunteers.phone')">
            <UiInput v-model="form.phone" type="tel" autocomplete="tel" />
          </UiFormField>
          <UiFormField v-if="canViewDob" :label="t('volunteers.dateOfBirth')" :error="fieldError('date_of_birth')">
            <UiInput v-model="form.date_of_birth" type="date" :max="maxBirthDate" data-testid="wizard-dob" />
          </UiFormField>
          <UiFormField :label="t('volunteers.gender')">
            <select v-model="form.gender" class="ui-select">
              <option value="">—</option>
              <option value="male">{{ t("volunteers.genderMale") }}</option>
              <option value="female">{{ t("volunteers.genderFemale") }}</option>
              <option value="other">{{ t("volunteers.genderOther") }}</option>
              <option value="prefer_not_to_say">{{ t("volunteers.genderPreferNotToSay") }}</option>
            </select>
          </UiFormField>
          <UiFormField :label="t('volunteers.nationality')">
            <UiInput v-model="form.nationality" />
          </UiFormField>
          <UiFormField v-if="canViewSensitive" :label="t('volunteers.idNumber')" :hint="t('volunteers.idHint')">
            <UiInput v-model="form.national_id_number" data-testid="wizard-national-id" />
          </UiFormField>
        </div>
        <UiFormField :label="t('volunteers.volunteerType')" :hint="t('volunteers.volunteerTypeHint')">
          <select v-model="form.volunteer_type" class="ui-select">
            <option value="continuous">{{ t("volunteers.type.continuous") }} — {{ t("volunteers.typeHelp.continuous") }}</option>
            <option value="project_based">{{ t("volunteers.type.project_based") }} — {{ t("volunteers.typeHelp.project_based") }}</option>
            <option value="seasonal">{{ t("volunteers.type.seasonal") }} — {{ t("volunteers.typeHelp.seasonal") }}</option>
            <option value="event_based">{{ t("volunteers.type.event_based") }} — {{ t("volunteers.typeHelp.event_based") }}</option>
          </select>
        </UiFormField>
        <UiFormField :label="t('volunteers.photo')" :hint="t('volunteers.photoHint')">
          <UiFileUpload v-model="photoFile" accept="image/jpeg,image/png,image/webp" :max-size-mb="5" :preview-url="stored.photo_url" />
        </UiFormField>
      </div>

      <!-- Address -->
      <div v-show="activeSections.includes('address')" class="space-y-4">
        <div class="grid grid-cols-1 gap-3 md:grid-cols-2">
          <UiFormField :label="t('volunteers.addressLine1')"><UiInput v-model="form.address_line1" /></UiFormField>
          <UiFormField :label="t('volunteers.addressLine2')"><UiInput v-model="form.address_line2" /></UiFormField>
          <UiFormField :label="t('volunteers.city')"><UiInput v-model="form.city" /></UiFormField>
          <UiFormField :label="t('volunteers.state')"><UiInput v-model="form.state" /></UiFormField>
          <UiFormField :label="t('volunteers.postcode')"><UiInput v-model="form.postcode" /></UiFormField>
          <UiFormField :label="t('volunteers.country')"><UiInput v-model="form.country" /></UiFormField>
        </div>
      </div>

      <!-- Emergency contact -->
      <div v-show="activeSections.includes('emergency')" class="space-y-4">
        <p class="text-sm text-muted-foreground">{{ t("volunteers.emergencyHint") }}</p>
        <div class="grid grid-cols-1 gap-3 md:grid-cols-2">
          <UiFormField :label="t('volunteers.contactName')"><UiInput v-model="form.emergency_contact_name" /></UiFormField>
          <UiFormField :label="t('volunteers.relation')"><UiInput v-model="form.emergency_contact_relation" /></UiFormField>
          <UiFormField :label="t('volunteers.contactPhone')"><UiInput v-model="form.emergency_contact_phone" type="tel" /></UiFormField>
          <UiFormField :label="t('volunteers.contactEmail')" :error="fieldError('emergency_contact_email')">
            <UiInput v-model="form.emergency_contact_email" type="email" />
          </UiFormField>
        </div>
      </div>

      <!-- Availability -->
      <div v-show="activeSections.includes('availability')" class="space-y-4">
        <div class="grid grid-cols-1 gap-3 md:grid-cols-2">
          <UiFormField :label="t('volunteers.frequency')">
            <select v-model="form.availability_frequency" class="ui-select">
              <option value="">—</option>
              <option value="flexible">{{ t("volunteers.freq.flexible") }}</option>
              <option value="weekdays">{{ t("volunteers.freq.weekdays") }}</option>
              <option value="weekends">{{ t("volunteers.freq.weekends") }}</option>
              <option value="evenings">{{ t("volunteers.freq.evenings") }}</option>
              <option value="one_time">{{ t("volunteers.freq.one_time") }}</option>
              <option value="event_based">{{ t("volunteers.freq.event_based") }}</option>
            </select>
          </UiFormField>
          <UiFormField :label="t('volunteers.earliestStart')">
            <UiInput v-model="form.earliest_start_date" type="date" />
          </UiFormField>
          <UiFormField :label="t('volunteers.hoursMin')">
            <UiInput v-model.number="form.hours_per_week_min" type="number" min="0" inputmode="numeric" />
          </UiFormField>
          <UiFormField :label="t('volunteers.hoursMax')" :error="fieldError('hours_per_week_max')">
            <UiInput v-model.number="form.hours_per_week_max" type="number" min="0" inputmode="numeric" />
          </UiFormField>
          <UiFormField :label="t('volunteers.commitmentMonths')">
            <UiInput v-model.number="form.commitment_months" type="number" min="0" inputmode="numeric" />
          </UiFormField>
          <UiFormField :label="t('volunteers.travelRadius')">
            <UiInput v-model.number="form.travel_radius_km" type="number" min="0" inputmode="numeric" />
          </UiFormField>
        </div>
        <label class="inline-flex items-center gap-2 text-sm">
          <input v-model="form.willing_to_travel" type="checkbox" class="rounded border-input" />
          {{ t("volunteers.willingToTravel") }}
        </label>

        <div class="mt-4 border-t pt-4">
          <h4 class="mb-3 text-sm font-semibold">{{ t("volunteers.detailedSlots") }}</h4>
          <ul class="mb-3 space-y-2">
            <li v-for="slot in stored.availability_slots" :key="slot.id" class="flex items-center gap-2 rounded-md bg-slate-50 px-3 py-1 text-sm">
              <span class="font-medium">{{ dayLabel(slot.day_of_week) }}</span>
              <span>{{ timeLabel(slot.start_time) }} – {{ timeLabel(slot.end_time) }}</span>
              <UiIconButton
                size="sm"
                variant="danger"
                class="ml-auto"
                :label="t('common.removeItem', { name: `${dayLabel(slot.day_of_week)} ${timeLabel(slot.start_time)}` })"
                @click="deleteSub('availability', slot.id)"
              >
                <Trash2 class="size-3.5" />
              </UiIconButton>
            </li>
          </ul>
          <div class="flex flex-wrap items-end gap-2">
            <UiFormField :label="t('volunteers.day')" class="min-w-[8rem] flex-1">
              <select v-model.number="availDraft.day_of_week" class="ui-select">
                <option v-for="d in 7" :key="d" :value="d - 1">{{ dayLabel(d - 1) }}</option>
              </select>
            </UiFormField>
            <UiFormField :label="t('volunteers.startTime')" class="w-32">
              <UiInput v-model="availDraft.start_time" type="time" />
            </UiFormField>
            <UiFormField :label="t('volunteers.endTime')" class="w-32">
              <UiInput v-model="availDraft.end_time" type="time" />
            </UiFormField>
            <UiButton type="button" variant="outline" @click="addAvailabilitySlot">
              <Plus class="size-3.5" /> {{ t("common.add") }}
            </UiButton>
          </div>
        </div>
      </div>

      <!-- Skills & languages -->
      <div v-show="activeSections.includes('skillsLanguages')" class="space-y-6">
        <div>
          <h4 class="mb-3 text-sm font-semibold">{{ t("volunteers.skills") }}</h4>
          <ul v-if="stored.skills.length" class="mb-3 space-y-2">
            <li v-for="s in stored.skills" :key="s.id" class="flex items-center gap-2 rounded-md bg-slate-50 px-3 py-1 text-sm">
              <span class="flex-1 font-medium">{{ s.name }}</span>
              <UiBadge>{{ t(`volunteers.proficiency.${s.proficiency}`) }}</UiBadge>
              <span v-if="s.years_experience !== null" class="text-xs text-muted-foreground">
                {{ t("volunteers.yearsShort", { n: s.years_experience }) }}
              </span>
              <UiIconButton size="sm" variant="danger" :label="t('common.removeItem', { name: s.name })" @click="deleteSub('skills', s.id)">
                <Trash2 class="size-3.5" />
              </UiIconButton>
            </li>
          </ul>
          <div class="flex flex-wrap items-end gap-2">
            <UiFormField :label="t('volunteers.skillName')" class="min-w-[10rem] flex-1">
              <UiInput v-model="skillDraft.name" data-testid="skill-draft" @keydown.enter.prevent="addSkill" />
            </UiFormField>
            <UiFormField :label="t('volunteers.proficiencyLabel')" class="w-40">
              <select v-model="skillDraft.proficiency" class="ui-select">
                <option value="beginner">{{ t("volunteers.proficiency.beginner") }}</option>
                <option value="intermediate">{{ t("volunteers.proficiency.intermediate") }}</option>
                <option value="expert">{{ t("volunteers.proficiency.expert") }}</option>
              </select>
            </UiFormField>
            <UiFormField :label="t('volunteers.years')" class="w-24">
              <UiInput v-model.number="skillDraft.years_experience" type="number" min="0" inputmode="numeric" />
            </UiFormField>
            <UiButton type="button" variant="outline" @click="addSkill">
              <Plus class="size-3.5" /> {{ t("common.add") }}
            </UiButton>
          </div>
        </div>

        <div>
          <h4 class="mb-3 text-sm font-semibold">{{ t("volunteers.languages") }}</h4>
          <ul v-if="stored.languages.length" class="mb-3 space-y-2">
            <li v-for="l in stored.languages" :key="l.id" class="flex flex-wrap items-center gap-2 rounded-md bg-slate-50 px-3 py-1 text-sm">
              <span class="flex-1 font-medium">{{ l.language }}</span>
              <UiBadge>{{ t(`volunteers.langProficiency.${l.proficiency}`) }}</UiBadge>
              <span class="text-xs text-muted-foreground">{{ languageSkills(l) }}</span>
              <UiIconButton size="sm" variant="danger" :label="t('common.removeItem', { name: l.language })" @click="deleteSub('languages', l.id)">
                <Trash2 class="size-3.5" />
              </UiIconButton>
            </li>
          </ul>
          <div class="flex flex-wrap items-end gap-2">
            <UiFormField :label="t('volunteers.language')" class="min-w-[10rem] flex-1">
              <UiInput v-model="languageDraft.language" data-testid="language-draft" @keydown.enter.prevent="addLanguage" />
            </UiFormField>
            <UiFormField :label="t('volunteers.proficiencyLabel')" class="w-40">
              <select v-model="languageDraft.proficiency" class="ui-select">
                <option value="basic">{{ t("volunteers.langProficiency.basic") }}</option>
                <option value="conversational">{{ t("volunteers.langProficiency.conversational") }}</option>
                <option value="fluent">{{ t("volunteers.langProficiency.fluent") }}</option>
                <option value="native">{{ t("volunteers.langProficiency.native") }}</option>
              </select>
            </UiFormField>
            <UiButton type="button" variant="outline" @click="addLanguage">
              <Plus class="size-3.5" /> {{ t("common.add") }}
            </UiButton>
          </div>
          <div class="mt-2 flex flex-wrap gap-4 text-sm">
            <label class="inline-flex items-center gap-1.5"><input v-model="languageDraft.can_read" type="checkbox" /> {{ t("volunteers.canRead") }}</label>
            <label class="inline-flex items-center gap-1.5"><input v-model="languageDraft.can_write" type="checkbox" /> {{ t("volunteers.canWrite") }}</label>
            <label class="inline-flex items-center gap-1.5"><input v-model="languageDraft.can_speak" type="checkbox" /> {{ t("volunteers.canSpeak") }}</label>
          </div>
        </div>
        <p class="text-xs text-muted-foreground">{{ t("volunteers.draftsAutoAdded") }}</p>
      </div>

      <!-- Certifications -->
      <div v-show="activeSections.includes('certifications')" class="space-y-4">
        <ul v-if="stored.certifications.length" class="mb-3 space-y-2">
          <li v-for="c in stored.certifications" :key="c.id" class="flex items-center gap-2 rounded-md bg-slate-50 px-3 py-1 text-sm">
            <div class="min-w-0 flex-1">
              <p class="truncate font-medium">{{ c.name }}</p>
              <p class="text-xs text-muted-foreground">{{ c.issuing_organization }}</p>
            </div>
            <span v-if="c.issue_date" class="text-xs text-muted-foreground">{{ fmt.date(c.issue_date) }}</span>
            <UiIconButton size="sm" variant="danger" :label="t('common.removeItem', { name: c.name })" @click="deleteSub('certifications', c.id)">
              <Trash2 class="size-3.5" />
            </UiIconButton>
          </li>
        </ul>
        <div class="grid grid-cols-1 gap-3 md:grid-cols-2">
          <UiFormField :label="t('volunteers.certName')"><UiInput v-model="certDraft.name" /></UiFormField>
          <UiFormField :label="t('volunteers.issuer')"><UiInput v-model="certDraft.issuing_organization" /></UiFormField>
          <UiFormField :label="t('volunteers.issueDate')"><UiInput v-model="certDraft.issue_date" type="date" /></UiFormField>
          <UiFormField :label="t('volunteers.expiryDate')"><UiInput v-model="certDraft.expiry_date" type="date" /></UiFormField>
        </div>
        <UiButton type="button" variant="outline" @click="addCertification">
          <Plus class="size-3.5" /> {{ t("volunteers.addCert") }}
        </UiButton>
      </div>

      <!-- Interests -->
      <div v-show="activeSections.includes('interests')" class="space-y-4">
        <UiFormField :label="t('volunteers.interestsLabel')" :hint="t('volunteers.interestsHint')">
          <UiTagInput v-model="form.interests" :placeholder="t('volunteers.interestsPlaceholder')" />
        </UiFormField>
        <div v-if="interestSuggestions.length">
          <p class="mb-2 text-xs text-muted-foreground">{{ t("volunteers.suggestedInterests") }}</p>
          <div class="flex flex-wrap gap-1.5">
            <button
              v-for="label in interestSuggestions"
              :key="label"
              type="button"
              class="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-1 text-xs text-slate-700 transition-colors hover:bg-slate-200"
              @click="addInterest(label)"
            >
              <Plus class="size-3" aria-hidden="true" /> {{ label }}
            </button>
          </div>
        </div>
      </div>

      <!-- Health -->
      <div v-if="canViewSensitive" v-show="activeSections.includes('health')" class="space-y-3" data-testid="wizard-health-section">
        <p class="rounded-md bg-blue-50 px-3 py-2 text-sm text-blue-800">{{ t("volunteers.healthDisclaimer") }}</p>
        <UiFormField :label="t('volunteers.allergies')"><UiTextarea v-model="form.allergies" :rows="2" data-testid="wizard-allergies" /></UiFormField>
        <UiFormField :label="t('volunteers.medicalConditions')"><UiTextarea v-model="form.medical_conditions" :rows="2" data-testid="wizard-medical-conditions" /></UiFormField>
        <UiFormField :label="t('volunteers.accessibility')"><UiTextarea v-model="form.accessibility_needs" :rows="2" data-testid="wizard-accessibility-needs" /></UiFormField>
        <UiFormField :label="t('volunteers.dietary')"><UiTextarea v-model="form.dietary_restrictions" :rows="2" data-testid="wizard-dietary-restrictions" /></UiFormField>
      </div>

      <!-- Background + references -->
      <div v-show="activeSections.includes('backgroundReferences')" class="space-y-5">
        <div>
          <h4 class="mb-3 text-sm font-semibold">{{ t("volunteers.backgroundCheck") }}</h4>
          <UiFormField :label="t('volunteers.backgroundStatus')">
            <select v-model="form.background_check_status" class="ui-select">
              <option value="not_required">{{ t("volunteers.bgStatus.not_required") }}</option>
              <option value="pending">{{ t("volunteers.bgStatus.pending") }}</option>
              <option value="cleared">{{ t("volunteers.bgStatus.cleared") }}</option>
              <option value="failed">{{ t("volunteers.bgStatus.failed") }}</option>
            </select>
          </UiFormField>
          <label class="mt-3 inline-flex items-center gap-2 text-sm">
            <input v-model="form.background_check_consent" type="checkbox" class="rounded border-input" />
            {{ t("volunteers.bgConsent") }}
          </label>
        </div>

        <div>
          <h4 class="mb-3 text-sm font-semibold">{{ t("volunteers.references") }}</h4>
          <ul v-if="stored.references.length" class="mb-3 space-y-2">
            <li v-for="r in stored.references" :key="r.id" class="flex items-center gap-2 rounded-md bg-slate-50 px-3 py-1 text-sm">
              <div class="min-w-0 flex-1">
                <p class="truncate font-medium">{{ r.name }}</p>
                <p class="text-xs text-muted-foreground">{{ r.relation }} · {{ r.email || r.phone }}</p>
              </div>
              <UiIconButton size="sm" variant="danger" :label="t('common.removeItem', { name: r.name })" @click="deleteSub('references', r.id)">
                <Trash2 class="size-3.5" />
              </UiIconButton>
            </li>
          </ul>
          <div class="grid grid-cols-1 gap-3 md:grid-cols-2">
            <UiFormField :label="t('volunteers.refName')"><UiInput v-model="referenceDraft.name" /></UiFormField>
            <UiFormField :label="t('volunteers.refRelation')"><UiInput v-model="referenceDraft.relation" /></UiFormField>
            <UiFormField :label="t('volunteers.refPhone')"><UiInput v-model="referenceDraft.phone" type="tel" /></UiFormField>
            <UiFormField :label="t('volunteers.refEmail')" :error="fieldError('reference_email')">
              <UiInput v-model="referenceDraft.email" type="email" />
            </UiFormField>
            <UiFormField :label="t('volunteers.refYearsKnown')">
              <UiInput v-model.number="referenceDraft.years_known" type="number" min="0" inputmode="numeric" />
            </UiFormField>
            <UiFormField :label="t('volunteers.refNotes')"><UiInput v-model="referenceDraft.notes" /></UiFormField>
          </div>
          <UiButton type="button" variant="outline" class="mt-3" @click="addReference">
            <Plus class="size-3.5" /> {{ t("volunteers.addReference") }}
          </UiButton>
        </div>
      </div>

      <!-- Motivation + documents + consents -->
      <div v-show="activeSections.includes('motivationAgreements')" class="space-y-5">
        <UiFormField :label="t('volunteers.motivation')"><UiTextarea v-model="form.motivation" :rows="4" /></UiFormField>
        <UiFormField :label="t('volunteers.previousExperience')"><UiTextarea v-model="form.previous_experience" :rows="3" /></UiFormField>
        <UiFormField v-if="canViewSensitive" :label="t('volunteers.notesInternal')" :hint="t('volunteers.notesInternalHint')">
          <UiTextarea v-model="form.notes_internal" :rows="2" data-testid="wizard-notes-internal" />
        </UiFormField>

        <div>
          <h4 class="mb-3 text-sm font-semibold">{{ t("volunteers.documents") }}</h4>
          <ul v-if="stored.documents.length" class="mb-3 space-y-2">
            <li v-for="d in stored.documents" :key="d.id" class="flex items-center gap-2 rounded-md bg-slate-50 px-3 py-1 text-sm">
              <PrivateFileLink v-if="d.file_url" :href="d.file_url" :refresh="() => freshDocumentLink(d.id)" class="flex-1 truncate underline" data-testid="document-link">{{ d.description || t(`volunteers.docCategory.${d.category}`) }}</PrivateFileLink>
              <span v-else class="flex-1 truncate" data-testid="document-nolink">{{ d.description || t(`volunteers.docCategory.${d.category}`) }}</span>
              <UiBadge>{{ t(`volunteers.docCategory.${d.category}`) }}</UiBadge>
              <UiIconButton
                size="sm"
                variant="danger"
                :label="t('common.removeItem', { name: d.description || t(`volunteers.docCategory.${d.category}`) })"
                @click="deleteSub('documents', d.id)"
              >
                <Trash2 class="size-3.5" />
              </UiIconButton>
            </li>
          </ul>
          <div class="grid grid-cols-1 items-end gap-3 md:grid-cols-2">
            <UiFormField :label="t('volunteers.docCategoryLabel')">
              <select v-model="documentDraft.category" class="ui-select">
                <option value="resume">{{ t("volunteers.docCategory.resume") }}</option>
                <option value="id_copy">{{ t("volunteers.docCategory.id_copy") }}</option>
                <option value="background_check">{{ t("volunteers.docCategory.background_check") }}</option>
                <option value="other">{{ t("volunteers.docCategory.other") }}</option>
              </select>
            </UiFormField>
            <UiFormField :label="t('volunteers.docDescription')"><UiInput v-model="documentDraft.description" /></UiFormField>
            <div class="md:col-span-2">
              <UiFileUpload v-model="documentDraft.file" accept=".pdf,image/jpeg,image/png,image/webp,.doc,.docx" :max-size-mb="10" />
            </div>
          </div>
        </div>

        <VolunteerConsents v-model="consents" :volunteer="stored" />
        <p
          v-if="!allRequiredAgreementsAccepted"
          class="flex items-start gap-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900"
        >
          <AlertTriangle class="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
          {{ t("volunteers.consentsMissingOnEdit") }}
        </p>
      </div>

      <!-- Footer -->
      <div class="flex items-center justify-between gap-2 border-t border-slate-100 pt-4">
        <UiButton variant="ghost" type="button" :disabled="currentStep === 0" @click="prev">
          <ChevronLeft class="size-4" /> {{ t("common.previous") }}
        </UiButton>
        <UiButton v-if="!isLastStep" type="button" data-testid="wizard-next" @click="next">
          {{ t("common.next") }} <ChevronRight class="size-4" />
        </UiButton>
        <UiButton v-else type="button" :loading="saving" data-testid="wizard-submit" @click="submit">
          <Check class="size-4" /> {{ t("volunteers.save") }}
        </UiButton>
      </div>
    </div>
  </UiModal>
</template>
