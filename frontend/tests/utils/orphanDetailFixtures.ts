import { vi } from "vitest";
import { defineComponent, h, ref } from "vue";
import UiTagInput from "~/components/ui/TagInput.vue";
import type {
  OrphanConsent, OrphanDetail, OrphanDocument, OrphanHealth, OrphanHistory, OrphanIdentity, OrphanMedia,
} from "~/types/orphans";
import { orphanComponents, orphanStubs } from "./orphanScreenFixtures";

/**
 * The orphan file's detail screens (`/orphans/[id]`, its tabs and windows): globals, light stubs and invented files.
 * Every person here is made up; no real child's data.
 */

export const UiModal = defineComponent({
  // Boolean, as the real one: a bare `open` attribute opens it.
  props: { open: Boolean, title: String, size: String, dirty: Boolean, guard: { type: Boolean, default: true } },
  emits: ["close"],
  render() {
    if (!this.open) return null;
    return h("div", { "data-testid": "modal", "data-title": this.title }, [this.$slots.default?.(), h("footer", this.$slots.footer?.())]);
  },
});

export const UiIconButton = defineComponent({
  props: ["label", "size", "variant"],
  emits: ["click"],
  render() {
    return h("button", { type: "button", "aria-label": this.label, onClick: (e: Event) => this.$emit("click", e) }, this.$slots.default?.());
  },
});

/** The step-up window: open shows a "verified" button (the real one asks for a password or a code). */
export const OrphanStepUpModal = defineComponent({
  props: ["open"],
  emits: ["verified", "close"],
  render() {
    if (!this.open) return null;
    return h("div", { "data-testid": "step-up" }, [
      h("button", { type: "button", "data-testid": "step-up-ok", onClick: () => this.$emit("verified") }),
      h("button", { type: "button", "data-testid": "step-up-cancel", onClick: () => this.$emit("close") }),
    ]);
  },
});

export const detailStubs = { ...orphanStubs, UiModal, UiIconButton, OrphanStepUpModal };
export const detailComponents = { ...orphanComponents, UiTagInput };
export const detailMount = { global: { stubs: detailStubs, components: detailComponents } };

export interface DetailNuxt {
  api: {
    get: ReturnType<typeof vi.fn>;
    post: ReturnType<typeof vi.fn>;
    put: ReturnType<typeof vi.fn>;
    patch: ReturnType<typeof vi.fn>;
    delete: ReturnType<typeof vi.fn>;
    upload: ReturnType<typeof vi.fn>;
    download: ReturnType<typeof vi.fn>;
    resolveError: (err: unknown) => string;
  };
  toast: { success: ReturnType<typeof vi.fn>; error: ReturnType<typeof vi.fn> };
  confirm: ReturnType<typeof vi.fn>;
  router: { push: ReturnType<typeof vi.fn>; replace: ReturnType<typeof vi.fn> };
}

/** useApi / useCharity / useToast / useConfirm / useI18n / useRoute / useRouter as globals; every call answers `undefined` until mocked. */
export function stubDetailNuxt(permissions: string[] = [], params: Record<string, string> = { id: "o-1" }): DetailNuxt {
  const api = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(() => Promise.resolve()),
    upload: vi.fn(),
    download: vi.fn(() => Promise.resolve()),
    resolveError: (err: unknown) => String((err as { detail?: unknown } | null)?.detail ?? "error"),
  };
  const toast = { success: vi.fn(), error: vi.fn() };
  const confirm = vi.fn(() => Promise.resolve(true));
  const router = { push: vi.fn(), replace: vi.fn() };
  const perms = new Set(permissions);
  const g = globalThis as Record<string, unknown>;
  g.useApi = () => api;
  g.useToast = () => toast;
  g.useConfirm = () => ({ confirm, prompt: vi.fn(() => Promise.resolve("")) });
  g.useCharity = () => ({ current: ref({ id: "c-1" }), hasPermission: (p: string) => perms.has(p) });
  g.usePageTitle = () => {};
  g.useRoute = () => ({ path: `/orphans/${params.id}`, params, query: {} });
  g.useRouter = () => router;
  g.useI18n = () => ({
    t: (key: string, params?: Record<string, unknown>) => (params ? `${key}:${JSON.stringify(params)}` : key),
    te: () => true,
    locale: ref("tr"),
  });
  return { api, toast, confirm, router };
}

/** Back to setup.ts's plain route (the detail stub replaces it). */
export function resetDetailRoute() {
  const g = globalThis as Record<string, unknown>;
  g.useRoute = () => ({ path: "/", params: {}, query: {} });
}

export function makeDetail(overrides: Partial<OrphanDetail> = {}): OrphanDetail {
  return {
    id: "o-1", file_number: "YT-000007", legacy_code: "", child_id: "b-1", household_id: "h-1",
    household_code: "H-2026-0001", first_name: "Deniz", last_name: "Örnek", full_name: "Deniz Örnek", gender: "female",
    birth_date: "2016-03-14", birth_date_estimated: false, age: 10, community: "Örnekköy", country: "Deneme Ülkesi", city: "Örnekşehir",
    orphan_class: "paternal", classes: ["paternal"], class_accepted: true, status: "active", waiting_days: 12, on_waiting_list: true,
    responsible_worker: { id: "u-1", name: "Ayla Deneme" }, next_visit_date: "2027-01-10", attends_school: true, open_items: 1,
    mother_tongue: "Türkçe", languages: ["Türkçe", "Arapça"],
    source_partner: "", source_period: "", father_name: "", mother_name: "", father_status_year: null, mother_status_year: null,
    household_district: "", household_address: "", household_family_size: null, child_notes: "",
    father_status: "deceased", father_status_date: "2022-05-01", father_cause: "illness", father_evidence: "document", father_verification: "verified",
    mother_status: "alive", mother_status_date: null, mother_cause: "", mother_evidence: "", mother_verification: "unverified",
    lives_with: "mother", caregiver_name: "Selin Örnek", caregiver_relation: "anne", caregiver_birth_year: 1988, caregiver_phone: "+90 555 000 00 00",
    caregiver_work: "daily", legal_representative: "custodial_parent", not_attending_reason: "", school_type: "primary", grade: "4",
    attendance: "regular", performance: "average", extra_courses: "", school_costs: "", teacher_note: "",
    hobbies: "Resim", favourite_subjects: "Matematik", dream: "Öğretmen olmak", talents: "Çizim", own_words: "",
    status_reason: "", status_note: "", status_changed_at: null, intake_date: "2025-09-01", planned_exit_date: "2034-06-30",
    planned_exit_route: "age_limit", waiting_since: "2026-11-19",
    fiqh_orphan: true, fiqh_note: "Not a religious ruling.", father_missing_months: null, mother_missing_months: null,
    siblings: [], open_documents: [], open_consents: ["image_use"], created_at: "2025-09-01T09:00:00Z", updated_at: "2026-11-30T09:00:00Z",
    identity_hidden: true, health_hidden: true,
    can: { edit: true, identity: true, health: true, decide: true, settings: false },
    household_members: 3, age_in_intake_range: true,
    pending_decision: null, score: { total: 64, scored: true, waiting_points: 4 }, custom: {}, household_custom: {}, custom_missing: [],
    ...overrides,
  };
}

export function makeIdentity(overrides: Partial<OrphanIdentity> = {}): OrphanIdentity {
  return {
    name_native: "دنيز", birthplace: "Örnekşehir", nationality: "Deneme", id_document_type: "Kimlik kartı", id_number: "00000000001",
    school_name: "Örnek İlkokulu", beneficiary_national_id: "", beneficiary_document_type: "", custom: {}, household_custom: {}, ...overrides,
  };
}

export function makeHealth(overrides: Partial<OrphanHealth> = {}): OrphanHealth {
  return {
    general_health: "good", chronic_illness: "", functioning: { seeing: "some", hearing: "no_difficulty" }, height_cm: 138, weight_kg: "31.5",
    vaccination: "complete", medication: "", last_checkup: "2026-09-01", psychosocial_note: "", referrals: "", caregiver_health: "", ...overrides,
  };
}

export function makeDocument(overrides: Partial<OrphanDocument> = {}): OrphanDocument {
  return {
    doc_type: "death_certificate", required: true, present: true, issued_on: "2022-05-03", valid_until: null, problem: "", verified: true,
    verified_by: { id: "u-1", name: "Ayla Deneme" }, verified_at: "2025-09-02T10:00:00Z", has_file: true, note: "", updated_at: null, ...overrides,
  };
}

export function makeMedia(overrides: Partial<OrphanMedia> = {}): OrphanMedia {
  return {
    id: "m-1", kind: "drawing", url: "https://files.example.test/m-1", content_type: "image/jpeg", captured_on: "2026-10-01", consent_id: null,
    expires_on: null, expired: false, approved: false, approved_by: null, approved_at: null, note: "",
    created_at: "2026-10-01T10:00:00Z", ...overrides,
  };
}

export function makeConsent(overrides: Partial<OrphanConsent> = {}): OrphanConsent {
  return {
    id: "k-1", purpose: "registration", given_by_type: "custodial_parent", given_by_name: "Selin Örnek", child_assent: "informed", child_age_band: "7_11",
    method: "signature", witness_name: "", language: "tr", text_version: "v1", given_on: "2025-09-01", valid_until: null, withdrawn_at: null,
    withdrawal_reason: "", in_force: true, assent_warning: "", recorded_by: { id: "u-1", name: "Ayla Deneme" }, created_at: "2025-09-01T10:00:00Z", ...overrides,
  };
}

export function makeHistory(overrides: Partial<OrphanHistory> = {}): OrphanHistory {
  return { changes: [], care: [], status: [], ...overrides };
}
