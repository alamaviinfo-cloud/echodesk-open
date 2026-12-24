<script setup lang="ts">
import { useCamSaved } from "~/utils/camMoments";
import type { Charity } from "~/types";
import { DEFAULT_TIMEZONE } from "~/utils/organizationForm";
import { settingsLabelKey } from "~/utils/settingsDirectory";
import UiSection from "~/components/ui/Section.vue";

/**
 * Settings → Organization details: name and contact details, time zone and language, and the brand colour, with one
 * Save (`PATCH /charities/{id}`). The logo uploads at once. Read-only without charity.edit.
 */
const props = defineProps<{ readonly: boolean }>();

const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const toast = useToast();

const form = reactive({
  name: "", description: "", website: "", email: "", phone: "", address: "", privacy_policy_url: "", timezone: DEFAULT_TIMEZONE,
  default_locale: "en" as "en" | "tr",
});
const color = ref("");
const localeOptions = computed(() => [
  { value: "en", label: t("organization.locales.en") },
  { value: "tr", label: t("organization.locales.tr") },
]);
const saving = ref(false);
const { saved, flash } = useCamSaved();

function fill() {
  const c = charity.current.value;
  if (!c) return;
  Object.assign(form, {
    name: c.name, description: c.description, website: c.website, email: c.email, phone: c.phone, address: c.address || "",
    privacy_policy_url: c.privacy_policy_url ?? "", timezone: c.timezone || DEFAULT_TIMEZONE, default_locale: c.default_locale ?? "en",
  });
  color.value = c.primary_color || "";
}
watch(() => charity.current.value?.id, fill, { immediate: true });

async function save() {
  const current = charity.current.value;
  if (!current || props.readonly) return;
  saving.value = true;
  try {
    const updated = await api.patch<Charity>(`/charities/${current.id}`, {
      ...form,
      primary_color: color.value,
    });
    // Other pages (the header) and the theme read from the current charity.
    charity.setCurrent({ ...current, ...updated });
    toast.success(t("settings.charitySaved"));
    flash();
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiCard class="p-5 sm:p-6">
    <h2 class="mb-5 font-semibold">{{ t(settingsLabelKey("general")) }}</h2>
    <form data-testid="settings-general-form" @submit.prevent="save">
      <fieldset :disabled="readonly" class="min-w-0 space-y-v2-24">
        <UiSection :title="t('settings.generalParts.contact')" :level="3" flush data-testid="settings-part-contact">
          <div class="space-y-4">
            <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <UiFormField :label="t('common.name')"><UiInput v-model="form.name" /></UiFormField>
              <UiFormField :label="t('settings.website')"><UiInput v-model="form.website" type="url" placeholder="https://" /></UiFormField>
              <UiFormField :label="t('common.email')"><UiInput v-model="form.email" type="email" /></UiFormField>
              <UiFormField :label="t('settings.phone')">
                <UiInput v-model="form.phone" type="tel" :placeholder="t('settings.phonePlaceholder')" />
              </UiFormField>
            </div>
            <UiFormField :label="t('settings.address')"><UiTextarea v-model="form.address" :rows="2" /></UiFormField>
            <UiFormField :label="t('common.description')"><UiTextarea v-model="form.description" :rows="3" /></UiFormField>
            <UiFormField :label="t('settings.privacyPolicyUrl')" :hint="t('settings.privacyPolicyHint')">
              <UiInput v-model="form.privacy_policy_url" type="url" placeholder="https://" data-testid="settings-privacy-url" />
            </UiFormField>
          </div>
        </UiSection>

        <UiSection :title="t('settings.identity.title')" :level="3" data-testid="settings-part-identity">
          <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <UiFormField :label="t('settings.identity.timezone')">
              <AdminSettingsTimezonePicker v-model="form.timezone" />
            </UiFormField>
            <UiFormField :label="t('settings.identity.defaultLocale')" :hint="t('settings.identity.defaultLocaleHint')">
              <UiSelect v-model="form.default_locale" :options="localeOptions" />
            </UiFormField>
          </div>
        </UiSection>

        <UiSection :title="t('settings.brand.title')" :description="t('settings.brand.description')" :level="3" data-testid="settings-part-brand">
          <AdminSettingsBrandCard v-model:color="color" :readonly="readonly" />
        </UiSection>
      </fieldset>

      <div v-if="!readonly" class="mt-v2-24 flex justify-end">
        <UiButton :saved="saved" :loading="saving" type="submit" data-testid="settings-general-save">{{ t("common.save") }}</UiButton>
      </div>
    </form>
  </UiCard>
</template>
