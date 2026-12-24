import { computed, reactive, ref, watch } from "vue";
import type { Beneficiary, BeneficiaryHousehold } from "~/types";
import type { QuickPersonDraft } from "~/components/quick/QuickPersonFields.vue";
import type { QuickHomeDraft } from "~/components/quick/QuickHouseholdFields.vue";
import { useQuickFlow } from "~/composables/useQuickFlow";
import { useDuplicatePeople } from "~/composables/useDuplicatePeople";
import { useCharitySwitches } from "~/composables/useCharitySwitches";
import { todayIso } from "~/utils/date";
import { haptic } from "~/utils/haptics";

export const BENEFICIARY_STEPS = ["person", "home", "consent", "done"] as const;
export type BeneficiaryStep = (typeof BENEFICIARY_STEPS)[number];

export interface BeneficiaryFlowState {
  person: QuickPersonDraft;
  home: QuickHomeDraft;
  consent: boolean;
  /** Household created by an attempt whose person save failed: a retry reuses it. */
  householdId: string | null;
  saved: { id: string; name: string; code: string } | null;
  photoFailed: boolean;
}

function initial(): BeneficiaryFlowState {
  return {
    person: { firstName: "", lastName: "", phone: "", birthYear: "", birthDate: "", exactDate: false, gender: "" },
    home: { mode: "none", address: "", district: "", city: "", size: 1, existing: null },
    consent: false, householdId: null, saved: null, photoFailed: false,
  };
}

/** "1985" → "1985-01-01" (only the year known), an exact date as is; "invalid" when it can't be a birthday. */
export function birthDateFrom(person: Pick<QuickPersonDraft, "birthYear" | "birthDate" | "exactDate">, today = todayIso()): string | null | "invalid" {
  if (person.exactDate) {
    if (!person.birthDate) return null;
    return person.birthDate > today ? "invalid" : person.birthDate;
  }
  const year = person.birthYear.trim();
  if (!year) return null;
  const n = Number(year);
  return /^\d{4}$/.test(year) && n >= 1900 && n <= Number(today.slice(0, 4)) ? `${year}-01-01` : "invalid";
}

/** `/quick/beneficiary`: the essentials → household → consent (+ ID photo) → done. */
export function useQuickBeneficiary() {
  const { t } = useI18n();
  const api = useApi();
  const charity = useCharity();
  const toast = useToast();
  const flow = useQuickFlow<BeneficiaryFlowState, BeneficiaryStep>({
    key: "beneficiary",
    steps: BENEFICIARY_STEPS,
    initial,
    isDirty: (s, step) => step !== "done" && !!(s.person.firstName.trim() || s.person.lastName.trim() || s.person.phone.trim()),
  });
  const { state } = flow;
  const photo = ref<File | null>(null);
  const saving = ref(false);
  const errors = reactive({ firstName: "", birth: "", existing: "", consent: "" });
  const switches = useCharitySwitches();
  const fullName = computed(() => `${state.person.firstName.trim()} ${state.person.lastName.trim()}`.trim());
  const duplicates = useDuplicatePeople(() => ({ fullName: fullName.value, phone: state.person.phone }));
  // Tenant: the ID photo and the duplicate hints live outside the flow's state; a switch drops them too.
  watch(() => charity.current.value?.id, (id, before) => {
    if (!before || id === before) return;
    photo.value = null;
    duplicates.clear();
  }, { flush: "sync" });
  const base = () => `/charities/${charity.current.value?.id}`;

  // An error goes away as soon as the person fixes the field.
  watch(() => state.person.firstName, () => (errors.firstName = ""));
  watch(() => [state.person.birthYear, state.person.birthDate, state.person.exactDate], () => (errors.birth = ""));
  watch(() => state.home.existing, () => (errors.existing = ""));
  watch(() => state.consent, () => (errors.consent = ""));

  function validatePerson(): boolean {
    errors.firstName = state.person.firstName.trim() ? "" : t("quick.person.firstNameRequired");
    errors.birth = birthDateFrom(state.person) === "invalid" ? t("quick.person.birthInvalid") : "";
    return !errors.firstName && !errors.birth;
  }
  function validateHome(): boolean {
    errors.existing = state.home.mode === "existing" && !state.home.existing ? t("quick.home.pickOne") : "";
    return !errors.existing;
  }

  async function householdId(at: string, moved: () => boolean): Promise<string | null> {
    if (state.home.mode === "existing") return state.home.existing?.id ?? null;
    if (state.home.mode !== "new") return null;
    if (state.householdId) return state.householdId;
    const { address, district, city, size } = state.home;
    const created = await api.post<BeneficiaryHousehold>(`${at}/households`, {
      head_name: fullName.value, phone: state.person.phone.trim(), address: address.trim(), district: district.trim(),
      city: city.trim(), family_size: size || null,
    });
    if (!moved()) state.householdId = created.id;
    return created.id;
  }

  /** The whole body is read before the first request, so a switch during the household's cannot change it. */
  async function createPerson(at: string, moved: () => boolean): Promise<Beneficiary> {
    const birth = birthDateFrom(state.person);
    const body = {
      first_name: state.person.firstName.trim(), last_name: state.person.lastName.trim(),
      phone: state.person.phone.trim(), gender: state.person.gender,
      date_of_birth: birth === "invalid" ? null : birth,
      is_head: state.home.mode === "new", consent_data: true,
    };
    const household = await householdId(at, moved);
    return api.post<Beneficiary>(`${at}/beneficiaries`, { ...body, household_id: household });
  }

  /** The ID/document photo: a sensitive file on the person's record (like other beneficiary documents). */
  async function sendPhoto(at: string, file: File, person: { id: string; name: string }): Promise<boolean> {
    const body = new FormData();
    body.append("file", file);
    body.append("name", t("quick.photo.fileName", { name: person.name }));
    body.append("beneficiary_id", person.id);
    body.append("is_sensitive", "true");
    body.append("tags", JSON.stringify([t("quick.photo.tag")]));
    try {
      await api.postFile(`${at}/files`, body);
      return true;
    } catch {
      toast.error(t("quick.photo.uploadFailed"));
      return false;
    }
  }

  async function uploadPhoto(): Promise<void> {
    const file = photo.value;
    const saved = state.saved;
    if (!file || !saved) return;
    const moved = switches.mark();
    const sent = await sendPhoto(base(), file, saved);
    if (moved()) return;
    state.photoFailed = !sent;
    if (sent) photo.value = null;
  }

  /** Saves the person; true when the record exists (the photo may still need a retry). */
  async function save(): Promise<boolean> {
    errors.consent = state.consent ? "" : t("quick.consent.required");
    if (errors.consent || saving.value) return false;
    saving.value = true;
    // Tenant: household, person and photo go to the organization the save started in. After a switch
    // the flow has started over (`useQuickFlow`): the person is finished there (its photo sent), the person hears it in
    // one line, and nothing is shown in the new organization.
    const at = base();
    const file = photo.value;
    const moved = switches.mark();
    try {
      const created = await createPerson(at, moved);
      if (moved()) {
        if (file) await sendPhoto(at, file, { id: created.id, name: created.full_name });
        toast.success(t("quick.cam.savedBefore"));
        return false;
      }
      state.saved = { id: created.id, name: created.full_name, code: created.code };
    } catch (err) {
      if (moved()) return false;
      toast.error(api.resolveError(err));
      haptic("error");
      return false;
    } finally {
      saving.value = false;
    }
    await uploadPhoto();
    haptic("success");
    return true;
  }

  /** The distribution flow's search text becomes the name (last word = surname) or the phone. */
  function prefill(typed: string) {
    const text = typed.trim();
    if (!text || state.person.firstName || state.person.phone) return;
    if (/\d{5,}/.test(text)) return void (state.person.phone = text);
    const words = text.split(/\s+/);
    state.person.lastName = words.length > 1 ? words.pop()! : "";
    state.person.firstName = words.join(" ");
  }

  function nextPerson() {
    photo.value = null;
    flow.reset();
  }

  return { flow, state, photo, saving, errors, duplicates, validatePerson, validateHome, save, uploadPhoto, prefill, nextPerson };
}
