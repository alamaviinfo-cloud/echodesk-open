import { computed, ref, watch, type Ref } from "vue";
import type { ApplicationForm } from "~/types/applications";
import { AGE_RANGES, GENDER_CODES, ageBounds, inboxFilterParams } from "~/utils/applicationFilters";
import { LANGS } from "~/utils/applicationTranslations";
import type { FilterDef, FilterModel } from "~/utils/filterBar";

/**
 * The inbox's extra filters as `UiFilterBar` definitions, plus the volunteer CSV export. Volunteer applications
 * (`volunteer`: the list shows only that kind) add the form, the answer filters and the export: an interest is one
 * option of the chosen (or only) form's "interests" question, the age bands only for people who may see birth dates
 * (`volunteers.view_sensitive` / `volunteers.verify_dob`), the export with `volunteers.export`.
 */
export function useApplicationInboxFilters(charityId: Ref<string | undefined>, volunteer: Ref<boolean>, model: Ref<FilterModel>) {
  const { t, locale } = useI18n();
  const api = useApi();
  const toast = useToast();
  const charity = useCharity();
  const forms = ref<ApplicationForm[]>([]);
  const exporting = ref(false);

  const canAge = computed(() => charity.hasPermission("volunteers.view_sensitive") || charity.hasPermission("volunteers.verify_dob"));
  const canExport = computed(() => volunteer.value && charity.hasPermission("volunteers.export"));

  watch([charityId, volunteer], async ([id, on]) => {
    forms.value = [];
    if (!id || !on) return;
    try {
      const list = await api.get<ApplicationForm[]>(`/charities/${id}/application-forms?kind=volunteer`);
      forms.value = Array.isArray(list) ? list : [];
    } catch {
      /* the form and interest filters are optional */
    }
  }, { immediate: true });

  // The interest choices come from the chosen form, or from the only volunteer form there is.
  const formId = computed(() => (typeof model.value.form === "string" ? model.value.form : forms.value.length === 1 ? forms.value[0]!.id : ""));
  const interests = computed(() => forms.value.find((f) => f.id === formId.value)?.fields.find((f) => f.maps_to === "interests")?.options ?? []);

  const ageLabel = (range: string) => {
    const { min, max } = ageBounds(range);
    return max === null ? t("applications.filters.ageFrom", { from: min }) : t("applications.filters.ageRange", { from: min, to: max });
  };

  const defs = computed<FilterDef[]>(() => {
    const list: FilterDef[] = [
      { type: "dateRange", label: t("applications.filters.submitted"), fromKey: "from", toKey: "to" },
      { type: "select", key: "language", label: t("applications.filters.language"), placeholder: t("applications.filters.anyLanguage"), options: LANGS.map((value) => ({ value, label: t(`applications.languages.${value}`) })) },
    ];
    if (!volunteer.value) return list;
    if (forms.value.length > 1) {
      list.push({ type: "select", key: "form", label: t("applications.filters.form"), placeholder: t("applications.filters.anyForm"), options: forms.value.map((f) => ({ value: f.id, label: f.title })) });
    }
    if (interests.value.length) {
      list.push({ type: "select", key: "interest", label: t("applications.filters.interest"), placeholder: t("applications.filters.anyInterest"), options: interests.value.map((value) => ({ value, label: value })) });
    }
    list.push(
      { type: "select", key: "gender", label: t("applications.filters.gender"), placeholder: t("applications.filters.anyGender"), options: GENDER_CODES.map((value) => ({ value, label: t(`applications.choices.gender.${value}`) })) },
      { type: "select", key: "ngo", label: t("applications.filters.ngo"), placeholder: t("applications.filters.anyNgo"), options: ["yes", "no"].map((value) => ({ value, label: t(`applications.filters.ngoAnswers.${value}`) })) },
    );
    if (canAge.value) {
      list.push({ type: "select", key: "age", label: t("applications.filters.age"), placeholder: t("applications.filters.anyAge"), options: AGE_RANGES.map((value) => ({ value, label: ageLabel(value) })) });
    }
    list.push({ type: "chips", key: "docs", label: t("applications.filters.documents"), options: [{ value: "1", label: t("applications.badges.documents"), family: "waiting" }] });
    return list;
  });

  /** The query names of the extra filters (`base` = kind, status, search, …). */
  const params = (base: [string, string][] = []) => new URLSearchParams([...base, ...inboxFilterParams(model.value, volunteer.value)]);

  async function exportCsv(base: [string, string][] = []) {
    exporting.value = true;
    try {
      const query = params([["kind", "volunteer"], ...base.filter(([name]) => name !== "kind"), ["lang", LANGS.find((l) => l === locale.value) ?? "en"]]);
      await api.download(`/charities/${charityId.value}/applications/export.csv?${query}`, "volunteer-applications.csv");
    } catch (err) {
      toast.error(api.resolveError(err));
    } finally {
      exporting.value = false;
    }
  }

  return { defs, params, canExport, exporting, exportCsv };
}
