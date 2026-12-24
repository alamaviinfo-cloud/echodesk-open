<script setup lang="ts">
import { onMounted, ref } from "vue";
import type { ApplicationKind } from "~/types/applications";
import type { Membership } from "~/types";
import type { FormMeta } from "~/composables/useApplicationFormEditor";

// Where accepted volunteers go (team and role) and who hears about new applications.
const props = defineProps<{ meta: FormMeta; kind: ApplicationKind; charityId: string }>();

const { t } = useI18n();
const api = useApi();
const charity = useCharity();
type Option = { id: string; label: string };
const teams = ref<Option[]>([]);
const roles = ref<Option[]>([]);
const members = ref<Option[]>([]);
const custom = ref(props.meta.notify_user_ids.length > 0);

const get = <T,>(path: string) => api.get<T>(`/charities/${props.charityId}${path}`).catch(() => null);

onMounted(async () => {
  const volunteer = props.kind === "volunteer";
  const [tm, r, m] = await Promise.all([
    volunteer && charity.hasPermission("teams.view") ? get<{ id: string; name: string }[]>("/teams") : null,
    volunteer ? get<{ id: string; name: string }[]>("/volunteer-roles") : null,
    charity.hasPermission("members.view") ? get<Membership[]>("/members") : null,
  ]);
  teams.value = (tm ?? []).map((x) => ({ id: x.id, label: x.name }));
  roles.value = (r ?? []).map((x) => ({ id: x.id, label: x.name }));
  members.value = (m ?? []).filter((x) => x.status === "active").map((x) => ({ id: x.user_id, label: x.user_name || x.user_email }));
});

function toggleMember(id: string, on: boolean) {
  const rest = props.meta.notify_user_ids.filter((x) => x !== id);
  props.meta.notify_user_ids = on ? [...rest, id] : rest;
}

function setCustom(on: boolean) {
  custom.value = on;
  if (!on) props.meta.notify_user_ids = [];
}

const SELECTS = computed(() => [
  { key: "team_id" as const, label: t("applications.targets.team"), options: teams.value },
  { key: "volunteer_role_id" as const, label: t("applications.targets.role"), options: roles.value },
]);
</script>

<template>
  <div class="space-y-5">
    <section v-if="kind === 'volunteer'" class="space-y-3">
      <div>
        <h3 class="text-sm font-semibold text-foreground">{{ t("applications.targets.title") }}</h3>
        <p class="text-sm text-slate-500">{{ t("applications.targets.hint") }}</p>
      </div>
      <div class="grid gap-3 sm:grid-cols-2">
        <UiFormField v-for="select in SELECTS" :key="select.key" :label="select.label">
          <select v-model="props.meta[select.key]" class="ui-select" :data-testid="`target-${select.key}`">
            <option :value="null">{{ t("applications.targets.none") }}</option>
            <option v-for="o in select.options" :key="o.id" :value="o.id">{{ o.label }}</option>
          </select>
        </UiFormField>
      </div>
    </section>
    <section class="space-y-2">
      <h3 class="text-sm font-semibold text-foreground">{{ t("applications.targets.notifyTitle") }}</h3>
      <label class="flex min-h-11 items-center gap-2 text-sm">
        <input type="radio" name="notify" :checked="!custom" class="size-4" @change="setCustom(false)" /> {{ t(`applications.targets.notifyDefault.${kind}`) }}
      </label>
      <label v-if="members.length" class="flex min-h-11 items-center gap-2 text-sm">
        <input type="radio" name="notify" :checked="custom" class="size-4" data-testid="notify-custom" @change="setCustom(true)" /> {{ t("applications.targets.notifyChosen") }}
      </label>
      <div v-if="custom" class="grid gap-1 pl-6 sm:grid-cols-2">
        <label v-for="m in members" :key="m.id" class="flex min-h-11 items-center gap-2 text-sm sm:min-h-0">
          <input type="checkbox" class="size-4" :checked="meta.notify_user_ids.includes(m.id)" @change="toggleMember(m.id, ($event.target as HTMLInputElement).checked)" />
          {{ m.label }}
        </label>
      </div>
    </section>
  </div>
</template>
