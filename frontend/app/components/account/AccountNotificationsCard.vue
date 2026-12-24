<script setup lang="ts">
/**
 * Which groups the daily e-mail counts (`GET/PUT /charities/{id}/notification-preferences`): the person's own choice
 * in this organization. A switch saves at once and goes back when saving fails. The bell itself cannot be switched off.
 */
interface Preference {
  group: string;
  email: boolean;
}

const { t, te } = useI18n();
const api = useApi();
const charity = useCharity();
const toast = useToast();

const rows = ref<Preference[]>([]);
const loading = ref(true);
const failed = ref(false);
const saving = ref("");
const url = () => `/charities/${charity.current.value?.id}/notification-preferences`;
// A group this version does not know yet still shows, under its own name.
const label = (group: string) => (te(`account.notifications.groups.${group}.label`) ? t(`account.notifications.groups.${group}.label`) : group);
const hint = (group: string) => (te(`account.notifications.groups.${group}.hint`) ? t(`account.notifications.groups.${group}.hint`) : "");

async function load() {
  loading.value = true;
  failed.value = false;
  try {
    rows.value = await api.get<Preference[]>(url());
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}
onMounted(load);

async function toggle(row: Preference) {
  if (saving.value) return;
  saving.value = row.group;
  row.email = !row.email;
  try {
    await api.put(url(), [{ group: row.group, email: row.email }]);
  } catch (err) {
    row.email = !row.email;
    toast.error(api.resolveError(err));
  } finally {
    saving.value = "";
  }
}
</script>

<template>
  <UiCard class="p-6" data-testid="account-notifications">
    <h2 class="font-semibold">{{ t("account.notifications.title") }}</h2>
    <p class="mt-0.5 text-sm text-slate-600">{{ t("account.notifications.hint") }}</p>
    <UiSkeletonList v-if="loading" class="mt-4" :rows="3" />
    <UiErrorState v-else-if="failed" compact @retry="load" />
    <ul v-else class="mt-4 divide-y divide-border">
      <li v-for="row in rows" :key="row.group" class="flex items-start gap-3 py-3">
        <span class="min-w-0 flex-1">
          <span :id="`notify-${row.group}`" class="block font-medium">{{ label(row.group) }}</span>
          <span :id="`notify-${row.group}-hint`" class="mt-0.5 block text-sm text-slate-600">{{ hint(row.group) }}</span>
        </span>
        <UiSwitch
          :checked="row.email"
          :disabled="!!saving"
          :busy="saving === row.group"
          :labelledby="`notify-${row.group}`"
          :describedby="`notify-${row.group}-hint`"
          :testid="`account-notify-${row.group}`"
          @change="toggle(row)"
        />
      </li>
    </ul>
  </UiCard>
</template>
