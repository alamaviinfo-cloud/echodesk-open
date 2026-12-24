import { computed, reactive, ref } from "vue";
import type { Volunteer } from "~/types";
import { isUnderMinimumAge, UNDER_MINIMUM_AGE } from "~/utils/volunteerAge";

/**
 * The new-volunteer page's state (`/volunteers/new`): the essentials in three sections, sub-items
 * (availability slots, skills, languages) kept here until the volunteer exists and sent right after it is created
 * (the create endpoint takes no nested items). Editing stays in `VolunteerWizard`.
 */
export function emptyVolunteerForm() {
  return {
    first_name: "", last_name: "", email: "", phone: "", date_of_birth: "", gender: "", volunteer_type: "continuous",
    availability_frequency: "", earliest_start_date: "", hours_per_week_min: null as number | null,
    hours_per_week_max: null as number | null, commitment_months: null as number | null,
    travel_radius_km: null as number | null, willing_to_travel: false,
    interests: [] as string[], motivation: "", previous_experience: "", notes_internal: "",
    agreed_code_of_conduct: false, agreed_data_privacy: false, agreed_photo_release: false, agreed_terms: false,
    consent_channel: "",
  };
}
export type VolunteerNewForm = ReturnType<typeof emptyVolunteerForm>;

/** Never on the device: the internal note, and consents, which are always ticked deliberately. */
export const VOLUNTEER_DRAFT_EXCLUDED = [
  "notes_internal", "agreed_code_of_conduct", "agreed_data_privacy", "agreed_photo_release", "agreed_terms", "consent_channel",
] as const;

type SubKind = "availability" | "skills" | "languages";
export interface PendingSlot { id: string; day_of_week: number; start_time: string; end_time: string }
export interface PendingSkill { id: string; name: string; proficiency: string; years_experience: number | null }
export interface PendingLanguage { id: string; language: string; proficiency: string; can_read: boolean; can_write: boolean; can_speak: boolean }

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function useVolunteerNewForm(charityId: () => string | null) {
  const { t } = useI18n();
  const api = useApi();
  const toast = useToast();

  const form = reactive(emptyVolunteerForm());
  const photo = ref<File | null>(null);
  const documentDraft = reactive({ category: "resume", description: "", file: null as File | null });
  const pending = reactive({ availability: [] as PendingSlot[], skills: [] as PendingSkill[], languages: [] as PendingLanguage[] });
  const skillDraft = reactive({ name: "", proficiency: "beginner", years_experience: null as number | null });
  const languageDraft = reactive({ language: "", proficiency: "conversational", can_read: true, can_write: true, can_speak: true });
  const slotDraft = reactive({ day_of_week: 0, start_time: "09:00", end_time: "17:00" });
  /** Errors show once a save was tried. */
  const attempted = ref(false);
  const saving = ref(false);
  /** The volunteer once created: a retry after a later step failed patches it instead of creating a second one. */
  const created = ref<Volunteer | null>(null);
  /** A date of birth the server refused (under 18) stays marked until it is changed. */
  const refusedDob = ref("");
  let tempId = 0;

  const errors = computed(() => {
    const e: Partial<Record<string, string>> = {};
    if (!form.first_name.trim()) e.first_name = t("volunteers.errors.firstNameRequired");
    if (!form.last_name.trim()) e.last_name = t("volunteers.errors.lastNameRequired");
    if (!form.email.trim()) e.email = t("volunteers.errors.emailRequired");
    else if (!EMAIL_RE.test(form.email.trim())) e.email = t("volunteers.errors.emailInvalid");
    const dob = form.date_of_birth;
    if (dob && (dob === refusedDob.value || isUnderMinimumAge(dob))) e.date_of_birth = t("volunteers.errors.underMinimumAge");
    const { hours_per_week_min: min, hours_per_week_max: max } = form;
    if (min != null && max != null && min > max) e.hours_per_week_max = t("volunteers.errors.hoursRange");
    if (!(form.agreed_code_of_conduct && form.agreed_data_privacy && form.agreed_terms)) e.agreements = t("volunteers.errorAgreementsRequired");
    return e;
  });
  const fieldError = (field: string) => (attempted.value ? errors.value[field] ?? "" : "");

  function add(kind: SubKind, item: Record<string, unknown>) {
    (pending[kind] as Array<Record<string, unknown>>).push({ id: `pending-${++tempId}`, ...item });
  }
  function remove(kind: SubKind, id: string) {
    const list = pending[kind] as Array<{ id: string }>;
    const at = list.findIndex((item) => item.id === id);
    if (at >= 0) list.splice(at, 1);
  }
  function addSlot() {
    add("availability", { day_of_week: Number(slotDraft.day_of_week), start_time: `${slotDraft.start_time}:00`, end_time: `${slotDraft.end_time}:00` });
  }
  function addSkill() {
    if (!skillDraft.name.trim()) return;
    add("skills", { ...skillDraft, name: skillDraft.name.trim() });
    Object.assign(skillDraft, { name: "", years_experience: null });
  }
  function addLanguage() {
    if (!languageDraft.language.trim()) return;
    add("languages", { ...languageDraft, language: languageDraft.language.trim() });
    languageDraft.language = "";
  }

  const hasPending = computed(() => pending.availability.length + pending.skills.length + pending.languages.length > 0);

  function payload(): Record<string, unknown> {
    return {
      ...form, first_name: form.first_name.trim(), last_name: form.last_name.trim(), email: form.email.trim(),
      date_of_birth: form.date_of_birth || null, earliest_start_date: form.earliest_start_date || null,
    };
  }

  // Each item leaves its buffer only after its POST succeeded, so a retry never sends one twice.
  async function flush(base: string): Promise<Volunteer | null> {
    let latest: Volunteer | null = null;
    for (const kind of ["skills", "languages", "availability"] as const) {
      const list = pending[kind] as Array<{ id: string }>;
      while (list.length) {
        const { id: _temp, ...item } = list[0]!;
        latest = (await api.post<Volunteer>(`${base}/${kind}`, item)) ?? latest;
        list.shift();
      }
    }
    return latest;
  }

  async function upload(base: string, path: string, fields: Record<string, string | File>) {
    const fd = new FormData();
    for (const [key, value] of Object.entries(fields)) fd.append(key, value);
    return await api.postFile<Volunteer>(`${base}/${path}`, fd);
  }

  /** The saved volunteer, or `null` when the form has errors or a step failed (the error is shown). */
  async function save(): Promise<Volunteer | null> {
    const id = charityId();
    if (saving.value || !id) return null;
    // A typed but never added skill or language would be lost silently: add it as if "Ekle" was pressed.
    addSkill();
    addLanguage();
    attempted.value = true;
    if (Object.keys(errors.value).length) return null;
    saving.value = true;
    try {
      const list = `/charities/${id}/volunteers`;
      created.value = created.value
        ? await api.patch<Volunteer>(`${list}/${created.value.id}`, payload())
        : await api.post<Volunteer>(list, payload());
      const base = `${list}/${created.value.id}`;
      let volunteer = (await flush(base)) ?? created.value;
      if (photo.value) volunteer = (await upload(base, "photo", { file: photo.value })) ?? volunteer;
      if (documentDraft.file) {
        const { category, description, file } = documentDraft;
        volunteer = (await upload(base, "documents", { file, category, description })) ?? volunteer;
      }
      toast.success(t("volunteers.saved"));
      return volunteer;
    } catch (err) {
      const { status, detail } = (err ?? {}) as { status?: number; detail?: unknown };
      if (status === 400 && detail === UNDER_MINIMUM_AGE) refusedDob.value = form.date_of_birth;
      else toast.error(api.resolveError(err));
      return null;
    } finally {
      saving.value = false;
    }
  }

  return {
    form, photo, documentDraft, pending, skillDraft, languageDraft, slotDraft, saving, created, hasPending,
    errors, fieldError, addSlot, addSkill, addLanguage, remove, save,
  };
}
export type VolunteerNewModel = ReturnType<typeof useVolunteerNewForm>;
