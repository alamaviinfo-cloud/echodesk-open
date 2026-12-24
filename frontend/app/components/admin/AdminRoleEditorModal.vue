<script setup lang="ts">
import { TriangleAlert } from "lucide-vue-next";
import type { Permission, Role } from "~/types";
import type { RoleDraft } from "~/utils/suggestedRoles";
import { roleDisplayDescription, roleDisplayName } from "~/utils/permissions";
import { useRoleGrantGuard } from "~/composables/useRoleGrantGuard";

// Create or edit a role. System roles keep their name and level (the API
// refuses changes to them); their permissions can still be tuned.
// A suggested role pre-fills a new one, which is created through the same role API.
const props = defineProps<{ open: boolean; role: Role | null; permissions: Permission[]; charityId: string; roles?: Role[]; preset?: RoleDraft | null }>();
const emit = defineEmits<{ close: []; saved: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();

const form = reactive({ name: "", description: "", level: 0, permissions: [] as string[] });
const nameError = ref("");
const saving = ref(false);
// System role descriptions are shown translated; only send one the user actually edited.
const shownDescription = ref("");
const isSystem = computed(() => !!props.role?.is_system);
// A non-owner cannot switch on what they lack nor raise a level to theirs — UI only (useRoleGrantGuard).
const guard = useRoleGrantGuard(() => props.roles ?? []);
const levelError = ref("");
let initialLevel = 0;
// A role at or above the editor's own level is read-only for a non-owner: lowering it would let them assign it.
const outranked = computed(() => !!props.role && !guard.value.isOwner && !guard.value.levelAllowed(props.role.hierarchy_level));

watch(
  () => [props.open, props.role?.id, props.preset] as const,
  ([open]) => {
    if (!open) return;
    const r = props.role;
    const draft = r ? null : (props.preset ?? null);
    // An own role keeps its stored name here (it is saved back); only a system role shows its translated name.
    form.name = r ? (r.is_system ? roleDisplayName(r.name, t) : r.name) : (draft?.name ?? "");
    form.description = r ? roleDisplayDescription(r, t) : (draft?.description ?? "");
    shownDescription.value = form.description;
    form.level = r?.hierarchy_level ?? draft?.level ?? 10;
    form.permissions = r ? [...r.permissions] : [...(draft?.permissions ?? [])];
    initialLevel = r ? form.level : -1;
    nameError.value = "";
    levelError.value = "";
  },
  { immediate: true },
);

async function save() {
  nameError.value = !isSystem.value && !form.name.trim() ? t("common.required") : "";
  const levelRaised = !isSystem.value && form.level !== initialLevel && !guard.value.levelAllowed(form.level);
  levelError.value = levelRaised ? t("roles.guard.levelTooHigh", { max: Math.max(0, guard.value.maxLevel - 1) }) : "";
  if (nameError.value || levelError.value || outranked.value) return;
  saving.value = true;
  // One charity for the whole save; an answer after a charity switch does not report to the new organization's page.
  const charityId = props.charityId;
  const base = `/rbac/charities/${charityId}/roles`;
  try {
    if (props.role) {
      const payload: Record<string, unknown> = { permission_codenames: form.permissions };
      if (form.description !== shownDescription.value) payload.description = form.description;
      if (!isSystem.value) Object.assign(payload, { name: form.name.trim(), hierarchy_level: form.level });
      await api.patch(`${base}/${props.role.id}`, payload);
      toast.success(t("roles.roleUpdated"));
    } else {
      await api.post(base, {
        name: form.name.trim(),
        description: form.description,
        hierarchy_level: form.level,
        permission_codenames: form.permissions,
      });
      toast.success(t("roles.roleCreated"));
    }
    if (charityId !== props.charityId) return;
    emit("saved");
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" size="xl" :title="role ? t('roles.editRole') : t('roles.createRole')" @close="emit('close')">
    <form id="role-editor-form" class="space-y-5" novalidate @submit.prevent="save">
      <div
        v-if="isSystem"
        class="flex items-start gap-3 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900"
        role="note"
        data-testid="system-role-warning"
      >
        <TriangleAlert class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        <div>
          <p class="font-semibold">{{ t("roles.systemWarningTitle") }}</p>
          <p class="mt-0.5">{{ t("roles.systemWarning") }}</p>
          <p v-if="role?.member_count" class="mt-1 font-medium">{{ t("roles.membersWithRole", role.member_count) }}</p>
        </div>
      </div>
      <p v-else-if="role?.member_count" class="text-sm text-slate-600" data-testid="role-member-count">
        {{ t("roles.membersWithRole", role.member_count) }}
      </p>

      <p v-if="outranked" class="rounded-v2-md border border-v2-border bg-v2-subtle px-v2-12 py-v2-8 text-v2-body-sm text-v2-text" role="note" data-testid="role-outranked">
        {{ t("roles.guard.outranked") }}
      </p>
      <div class="grid grid-cols-1 gap-v2-16 md:grid-cols-2">
        <UiFormField :label="t('roles.roleName')" :error="nameError" :required="!isSystem">
          <UiInput v-model="form.name" :disabled="isSystem" data-testid="role-name" />
        </UiFormField>
        <UiFormField :label="t('common.description')">
          <UiInput v-model="form.description" />
        </UiFormField>
      </div>
      <AdminRoleEditorV2Body v-model:level="form.level" v-model:selected="form.permissions" :permissions="permissions" :roles="roles ?? []" :role-id="role?.id" :is-system="isSystem" :guard="guard" :level-error="levelError" />
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton v-if="!outranked" type="submit" form="role-editor-form" :loading="saving" data-testid="role-save">{{ t("common.save") }}</UiButton>
    </template>
  </UiModal>
</template>
