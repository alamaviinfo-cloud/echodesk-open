<script setup lang="ts">
import { UserRound } from "lucide-vue-next";
import type { AccountLocale } from "~/utils/uiLocales";

const { t, setLocale } = useI18n();
const api = useApi();
const toast = useToast();
const { user, ensure, refresh } = useCurrentUser();
const accountLocale = useAccountLocale();

const form = reactive<{ first_name: string; last_name: string; phone: string; locale: AccountLocale }>({ first_name: "", last_name: "", phone: "", locale: "" });
// Each language by its own name; the first option names the organization's language it follows.
const NATIVE = { tr: "Türkçe", en: "English", ar: "العربية" } as const;
const localeOptions = computed(() => [
  { value: "", label: t("account.languageFollowOrg", { language: NATIVE[accountLocale.resolve("")] }) },
  { value: "tr", label: NATIVE.tr },
  { value: "en", label: NATIVE.en },
  { value: "ar", label: NATIVE.ar },
]);
const saving = ref(false);
const loadFailed = ref(false);

function fill() {
  form.first_name = user.value?.first_name ?? "";
  form.last_name = user.value?.last_name ?? "";
  form.phone = user.value?.phone ?? "";
  form.locale = user.value?.locale ?? "";
}

async function load() {
  loadFailed.value = !(await ensure());
  fill();
}

const dirty = computed(
  () =>
    !!user.value &&
    (form.first_name !== user.value.first_name ||
      form.last_name !== user.value.last_name ||
      form.phone !== user.value.phone ||
      form.locale !== (user.value.locale ?? "")),
);
useUnsavedGuard(dirty);

async function save() {
  saving.value = true;
  try {
    await api.patch("/auth/me", { ...form });
    await refresh();
    fill();
    await setLocale(accountLocale.resolve(form.locale));
    toast.success(t("account.profileSaved"));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}

onMounted(load);
</script>

<template>
  <UiCard class="p-6">
    <div class="mb-5 flex items-center gap-3">
      <div class="grid size-9 place-items-center rounded-lg bg-primary-50 text-primary-600" aria-hidden="true">
        <UserRound class="size-4" :stroke-width="2.5" />
      </div>
      <div>
        <h2 class="font-semibold">{{ t("account.profile") }}</h2>
        <p class="text-xs text-muted-foreground">{{ user?.email }}</p>
      </div>
    </div>

    <UiErrorState v-if="loadFailed" compact @retry="load" />
    <form v-else class="space-y-4" @submit.prevent="save">
      <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <UiFormField :label="t('account.firstName')">
          <UiInput v-model="form.first_name" autocomplete="given-name" />
        </UiFormField>
        <UiFormField :label="t('account.lastName')">
          <UiInput v-model="form.last_name" autocomplete="family-name" />
        </UiFormField>
      </div>
      <UiFormField :label="t('account.phone')">
        <UiInput v-model="form.phone" type="tel" inputmode="tel" autocomplete="tel" />
      </UiFormField>
      <UiFormField :label="t('common.language')">
        <UiSelect
          :model-value="form.locale"
          :options="localeOptions"
          data-testid="account-locale"
          @update:model-value="form.locale = $event as AccountLocale"
        />
      </UiFormField>
      <div class="flex justify-end">
        <UiButton type="submit" :loading="saving" :disabled="!dirty">{{ t("common.save") }}</UiButton>
      </div>
    </form>
  </UiCard>
</template>
