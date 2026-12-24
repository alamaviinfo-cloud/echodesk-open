<script setup lang="ts">
import { KeyRound } from "lucide-vue-next";
import UiSection from "~/components/ui/Section.vue";
import type { Permission, Role } from "~/types";
import { useRoleGrantGuard } from "~/composables/useRoleGrantGuard";
import { useSuggestedRoles } from "~/composables/useSuggestedRoles";
import { groupPermissions, permissionLabels, permissionPlainName, summarizePermissions } from "~/utils/permissions";
import { trimDraft } from "~/utils/roleGrantGuard";
import type { RoleDraft } from "~/utils/suggestedRoles";
import {
  canCreateSuggested,
  diffSuggestedPermissions,
  suggestedToDraft,
  type SuggestedRoleItem,
} from "~/utils/suggestedRoles";

/**
 * Module-offered ready roles (`GET /rbac/charities/{id}/suggested-roles`).
 * Renders a 2-column list + preview only while the organization is offered at least one suggestion.
 */
const props = defineProps<{
  roles: Role[];
  permissions: Permission[];
  charityId: string;
  canEdit: boolean;
}>();

const emit = defineEmits<{
  created: [role: Role];
  customize: [draft: RoleDraft];
  openExisting: [roleId: string];
}>();

const { t, te } = useI18n();
const api = useApi();
const toast = useToast();
const suggested = useSuggestedRoles();
const guard = useRoleGrantGuard(() => props.roles);

const selectedKey = ref("");

watch(
  () => suggested.items.value,
  (list) => {
    if (!list.length) {
      selectedKey.value = "";
      return;
    }
    if (!list.some((item) => item.key === selectedKey.value)) {
      selectedKey.value = list[0]!.key;
    }
  },
  { immediate: true },
);

onMounted(() => {
  void suggested.load();
});

defineExpose({ reload: suggested.load });

const selected = computed(
  () => suggested.items.value.find((item) => item.key === selectedKey.value) ?? suggested.items.value[0] ?? null,
);

const catalog = computed(() => groupPermissions(props.permissions));
const labels = permissionLabels(
  (key) => t(key),
  (key) => te(key),
);

function moduleLabel(mod: string): string {
  const candidates = [`permissions.modules.${mod}`, `modules.${mod}`];
  const found = candidates.find((key) => te(key));
  return found ? t(found) : mod;
}

function permLabel(codename: string): string {
  return permissionPlainName(codename, (key) => t(key), (key) => te(key));
}

const selectedSummary = computed(() => {
  if (!selected.value) return [];
  const summary = summarizePermissions(selected.value.permissions, catalog.value, labels);
  if (summary.length) return summary;
  // Fallback if the full permission catalog isn't loaded or lacks a module entry.
  const byMod = new Map<string, string[]>();
  for (const codename of selected.value.permissions) {
    const dot = codename.indexOf(".");
    const mod = dot === -1 ? codename : codename.slice(0, dot);
    const act = dot === -1 ? codename : codename.slice(dot + 1);
    const arr = byMod.get(mod) ?? [];
    arr.push(labels.action(act));
    byMod.set(mod, arr);
  }
  return [...byMod.entries()].map(([key, actions]) => ({
    key,
    label: moduleLabel(key),
    full: false,
    actions,
  }));
});

const selectedDiff = computed(() => {
  if (!selected.value || !selected.value.role_id || selected.value.matches) {
    return { added: [] as string[], removed: [] as string[] };
  }
  return diffSuggestedPermissions(selected.value.permissions, selected.value.role_permissions);
});

const existingRoleFound = computed(
  () => !!selected.value?.role_id && props.roles.some((role) => role.id === selected.value?.role_id),
);

const allowedAsIs = computed(() => (selected.value ? canCreateSuggested(selected.value, guard.value) : false));

function onCustomize(item: SuggestedRoleItem) {
  const { trimmed: _none, ...draft } = trimDraft(suggestedToDraft(item), guard.value);
  emit("customize", draft);
}

async function onCreate(item: SuggestedRoleItem) {
  try {
    const role = await suggested.createAsIs(item.key);
    toast.success(t("roles.suggested.created", { name: role.name }));
    emit("created", role);
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}
</script>

<template>
  <UiSection
    v-if="suggested.items.value.length"
    :title="t('roles.suggested.title')"
    :description="t('roles.suggested.subtitle')"
    flush
    class="mb-v2-24"
    data-testid="suggested-roles-section"
  >
    <div class="grid grid-cols-1 items-start gap-v2-16 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
      <div class="space-y-v2-8" data-testid="suggested-role-list">
        <button
          v-for="item in suggested.items.value"
          :key="item.key"
          type="button"
          class="flex w-full items-center justify-between gap-v2-12 rounded-v2-md border bg-v2-surface px-v2-16 py-v2-12 text-start transition-colors duration-150 hover:bg-v2-subtle focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :class="selected?.key === item.key ? 'border-v2-brand ring-1 ring-v2-brand' : 'border-v2-border'"
          :aria-pressed="selected?.key === item.key"
          :data-testid="`suggested-role-${item.key}`"
          @click="selectedKey = item.key"
        >
          <span class="flex min-w-0 items-center gap-v2-12">
            <span class="grid size-9 shrink-0 place-items-center rounded-v2-sm bg-v2-brand-soft text-v2-brand-text" aria-hidden="true">
              <KeyRound class="size-4" />
            </span>
            <span class="min-w-0">
              <span class="block truncate text-v2-body font-v2-strong text-v2-strong">{{ item.name }}</span>
              <span class="block truncate text-v2-caption text-v2-muted">
                {{ moduleLabel(item.module) }} · {{ t("roles.suggested.permCount", { count: item.permissions.length }) }}
              </span>
            </span>
          </span>
          <UiBadge v-if="!item.role_id" variant="primary" class="shrink-0">
            {{ t("roles.suggested.statusNew") }}
          </UiBadge>
          <UiBadge v-else-if="item.matches" variant="success" class="shrink-0">
            {{ t("roles.suggested.statusMatches") }}
          </UiBadge>
          <UiBadge v-else variant="warning" class="shrink-0">
            {{ t("roles.suggested.statusDiffers") }}
          </UiBadge>
        </button>
      </div>

      <UiCard
        v-if="selected"
        class="space-y-v2-12 p-v2-16"
        aria-live="polite"
        data-testid="suggested-role-preview"
      >
        <div class="flex items-start gap-v2-12">
          <div class="grid size-10 shrink-0 place-items-center rounded-v2-md bg-v2-brand-soft text-v2-brand-text" aria-hidden="true">
            <KeyRound class="size-5" />
          </div>
          <div class="min-w-0 flex-1">
            <h3 class="text-v2-title-sm font-v2-strong text-v2-strong">{{ selected.name }}</h3>
            <p class="text-v2-caption text-v2-muted">
              {{ moduleLabel(selected.module) }} · {{ t("roles.suggested.level", { level: selected.hierarchy_level }) }}
            </p>
          </div>
        </div>

        <p v-if="selected.description" class="text-v2-body-sm text-v2-text">
          {{ selected.description }}
        </p>

        <div
          v-if="selected.role_id && selected.matches"
          class="rounded-v2-md border border-v2-done-border bg-v2-done-surface px-v2-12 py-v2-8 text-v2-body-sm text-v2-done"
          data-testid="suggested-state-matches"
        >
          {{ t("roles.suggested.matchesBody") }}
        </div>

        <div
          v-else-if="selected.role_id && !selected.matches"
          class="space-y-v2-4 rounded-v2-md border border-v2-waiting-border bg-v2-waiting-surface px-v2-12 py-v2-8"
          data-testid="suggested-state-differs"
        >
          <p class="text-v2-body-sm font-v2-strong text-v2-waiting">
            {{ t("roles.suggested.differsTitle", { name: selected.name }) }}
          </p>
          <ul class="space-y-v2-4 text-v2-caption text-v2-text">
            <li v-for="code in selectedDiff.removed" :key="`rem-${code}`" class="flex items-center gap-v2-8">
              <span class="font-v2-strong text-v2-problem">−</span>
              <span>{{ permLabel(code) }}</span>
            </li>
            <li v-for="code in selectedDiff.added" :key="`add-${code}`" class="flex items-center gap-v2-8">
              <span class="font-v2-strong text-v2-done">+</span>
              <span>{{ permLabel(code) }}</span>
            </li>
          </ul>
          <p class="text-v2-caption text-v2-muted">{{ t("roles.suggested.differsNote") }}</p>
        </div>

        <div class="space-y-v2-8" data-testid="suggested-opens">
          <h4 class="text-v2-body-sm font-v2-strong text-v2-strong">{{ t("roles.suggested.opensTitle") }}</h4>
          <ul class="divide-y divide-v2-border rounded-v2-md border border-v2-border">
            <li v-for="line in selectedSummary" :key="line.key" class="flex flex-wrap items-baseline justify-between gap-v2-8 px-v2-12 py-v2-8 text-v2-body-sm">
              <span class="font-v2-strong text-v2-strong">{{ line.label }}</span>
              <span class="text-v2-muted">{{ line.full ? t("roles.fullAccess") : line.actions.join(", ") }}</span>
            </li>
          </ul>
        </div>

        <div v-if="selected.role_id" class="flex flex-wrap items-center justify-end gap-v2-8 border-t border-v2-border pt-v2-12">
          <UiButton
            v-if="canEdit && existingRoleFound"
            data-testid="suggested-open-existing"
            @click="emit('openExisting', selected.role_id)"
          >
            {{ t("roles.suggested.openRole") }}
          </UiButton>
        </div>

        <div v-else-if="suggested.canCreate.value" class="space-y-v2-8 border-t border-v2-border pt-v2-12">
          <p v-if="!allowedAsIs" class="text-v2-body-sm text-v2-waiting" data-testid="suggested-ceiling-note">
            {{ t("roles.suggested.ceilingNote") }}
          </p>
          <div class="flex flex-wrap items-center justify-between gap-v2-8">
            <span class="text-v2-caption text-v2-muted">{{ t("roles.suggested.unassignedNote") }}</span>
            <div class="flex flex-wrap items-center gap-v2-8">
              <UiButton
                variant="outline"
                :disabled="suggested.creatingKey.value === selected.key"
                data-testid="suggested-customize"
                @click="onCustomize(selected)"
              >
                {{ t("roles.suggested.customize") }}
              </UiButton>
              <UiButton
                :disabled="!allowedAsIs || suggested.creatingKey.value === selected.key"
                :loading="suggested.creatingKey.value === selected.key"
                data-testid="suggested-create"
                @click="onCreate(selected)"
              >
                {{ t("roles.suggested.createAsIs") }}
              </UiButton>
            </div>
          </div>
        </div>
      </UiCard>
    </div>
  </UiSection>
</template>
