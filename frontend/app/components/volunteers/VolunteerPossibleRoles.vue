<script setup lang="ts">
import { Plus, Sparkles, X } from "lucide-vue-next";
import type { Volunteer, VolunteerRole } from "~/types";

// Roles from the charity's catalogue that this volunteer could fill.
const props = defineProps<{
  charityId: string;
  volunteer: Volunteer;
  canEdit: boolean;
  roles: VolunteerRole[];
}>();

const emit = defineEmits<{ updated: [volunteer: Volunteer] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();

const showPicker = ref(false);
const base = computed(() => `/charities/${props.charityId}/volunteers/${props.volunteer.id}/possible-roles`);

const availableRoles = computed(() => {
  const taken = new Set(props.volunteer.possible_roles.map((r) => r.id));
  return props.roles.filter((r) => !taken.has(r.id));
});

// Spelled out in full so Tailwind's scanner generates every class.
const CHIP_COLORS: Record<string, string> = {
  rose: "bg-rose-100 text-rose-700",
  sky: "bg-sky-100 text-sky-700",
  emerald: "bg-emerald-100 text-emerald-700",
  amber: "bg-amber-100 text-amber-700",
  orange: "bg-orange-100 text-orange-700",
  violet: "bg-violet-100 text-violet-700",
  indigo: "bg-indigo-100 text-indigo-700",
  teal: "bg-teal-100 text-teal-700",
  cyan: "bg-cyan-100 text-cyan-700",
  slate: "bg-slate-100 text-slate-700",
  stone: "bg-stone-100 text-stone-700",
};

function chipColor(color: string): string {
  return CHIP_COLORS[color] ?? CHIP_COLORS.slate!;
}

async function run(request: () => Promise<Volunteer>): Promise<boolean> {
  try {
    emit("updated", await request());
    return true;
  } catch (err) {
    toast.error(api.resolveError(err));
    return false;
  }
}

async function addRole(roleId: string) {
  if (await run(() => api.post<Volunteer>(base.value, { role_id: roleId }))) showPicker.value = false;
}

function removeRole(roleId: string) {
  return run(() => api.delete<Volunteer>(`${base.value}/${roleId}`));
}
</script>

<template>
  <UiCard class="space-y-3 p-5" data-testid="volunteer-possible-roles">
    <div class="flex items-center justify-between gap-2">
      <h2 class="flex items-center gap-2 font-semibold">
        <Sparkles class="size-4 text-amber-500" aria-hidden="true" />
        {{ t("volunteers.possibleRoles") }}
      </h2>
      <UiButton
        v-if="canEdit && availableRoles.length > 0"
        variant="outline"
        size="sm"
        class="-my-1.5"
        :aria-expanded="showPicker"
        data-testid="possible-roles-toggle"
        @click="showPicker = !showPicker"
      >
        <Plus class="size-3.5" /> {{ t("volunteers.addRole") }}
      </UiButton>
    </div>
    <p class="text-xs text-muted-foreground">{{ t("volunteers.possibleRolesHint") }}</p>
    <div v-if="volunteer.possible_roles.length" class="flex flex-wrap gap-1.5">
      <span
        v-for="r in volunteer.possible_roles"
        :key="r.id"
        class="inline-flex items-center gap-0.5 rounded-md py-0.5 pl-2 text-xs font-medium"
        :class="[chipColor(r.color), canEdit ? 'pr-0.5' : 'pr-2']"
      >
        {{ r.name }}
        <UiIconButton
          v-if="canEdit"
          size="sm"
          class="size-6 text-current hover:bg-black/5"
          :label="t('common.removeItem', { name: r.name })"
          @click="removeRole(r.id)"
        >
          <X class="size-3" />
        </UiIconButton>
      </span>
    </div>
    <p v-else class="text-sm text-muted-foreground">—</p>
    <div v-if="showPicker" class="border-t pt-3">
      <p class="mb-2 text-xs font-medium text-muted-foreground">{{ t("volunteers.pickRole") }}</p>
      <div class="flex flex-wrap gap-1.5">
        <button
          v-for="r in availableRoles"
          :key="r.id"
          type="button"
          class="inline-flex items-center gap-1 rounded-md border px-2 py-1 text-xs font-medium transition-colors hover:bg-slate-50"
          :class="chipColor(r.color)"
          data-testid="possible-role-option"
          @click="addRole(r.id)"
        >
          <Plus class="size-3" aria-hidden="true" /> {{ r.name }}
        </button>
      </div>
    </div>
  </UiCard>
</template>
