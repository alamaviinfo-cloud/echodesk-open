<script setup lang="ts">
import { UserPlus } from "lucide-vue-next";
import type { Invitation, Role } from "~/types";
import { roleDisplayName } from "~/utils/permissions";

// The invitation link goes to the invited address by e-mail only (its token is never shown in lists); while the
// server cannot deliver e-mail it comes back once here, to hand over by hand.
const props = defineProps<{ open: boolean; roles: Role[]; charityId: string; grantableLevel: number }>();
const emit = defineEmits<{ close: []; created: [invitation: Invitation] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const fmt = useFormat();

const email = ref("");
const roleId = ref("");
const emailError = ref("");
const inviting = ref(false);
const created = ref<Invitation | null>(null);
// What the chosen role's menu will look like.
const chosenRole = computed(() => props.roles.find((r) => r.id === roleId.value) ?? null);

// An invitation never offers the system Owner role: ownership is handed over, not invited.
const invitableRoles = computed(() => props.roles.filter((r) => r.hierarchy_level < props.grantableLevel && !(r.is_system && r.name === "Owner")));

const roleOptions = computed(() =>
  [...invitableRoles.value]
    .sort((a, b) => b.hierarchy_level - a.hierarchy_level)
    .map((r) => ({ value: r.id, label: roleDisplayName(r.name, t, r.is_system) })),
);

// The narrow system Staff role comes first, then the organization's default role, then the lowest one offered.
function defaultRoleId(): string {
  const staff = invitableRoles.value.find((r) => r.is_system && r.name === "Staff");
  const preferred = staff ?? invitableRoles.value.find((r) => r.is_default);
  return preferred?.id ?? roleOptions.value.at(-1)?.value ?? "";
}

function reset() {
  email.value = "";
  emailError.value = "";
  roleId.value = defaultRoleId();
  created.value = null;
}

watch(() => props.open, (open) => open && reset(), { immediate: true });
watch(() => props.roles, () => {
  if (!roleId.value) roleId.value = defaultRoleId();
});

const link = computed(() => created.value?.invite_url ?? "");

async function invite() {
  emailError.value = "";
  if (!/^\S+@\S+\.\S+$/.test(email.value.trim())) {
    emailError.value = t("members.emailInvalid");
    return;
  }
  inviting.value = true;
  const charityId = props.charityId;
  try {
    const invitation = await api.post<Invitation>(`/charities/${charityId}/invitations`, {
      email: email.value.trim(),
      role_id: roleId.value || null,
    });
    // A charity switch while it ran: the invitation belongs to the previous organization's list, not this one.
    if (charityId !== props.charityId) return;
    created.value = invitation;
    toast.success(t("members.inviteCreated"));
    emit("created", invitation);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    inviting.value = false;
  }
}
</script>

<template>
  <UiModal
    :open="open"
    :title="t('members.invite')"
    :description="created ? undefined : t('members.inviteSubtitle')"
    :guard="!created"
    @close="emit('close')"
  >
    <div v-if="created" class="space-y-4" data-testid="invite-created">
      <template v-if="link">
        <p class="text-sm text-slate-700">{{ t("members.inviteLinkHint", { email: created.email }) }}</p>
        <PublicLinkCard :url="link" :title="t('members.inviteLinkTitle')" :download-name="`invite-${created.email}`" />
      </template>
      <p v-else class="text-sm text-slate-700" data-testid="invite-emailed">{{ t("members.inviteEmailed", { email: created.email }) }}</p>
      <p class="text-xs text-slate-600">{{ t("members.inviteExpires", { date: fmt.date(created.expires_at) }) }}</p>
    </div>
    <form v-else id="invite-member-form" class="space-y-4" novalidate @submit.prevent="invite">
      <UiFormField :label="t('common.email')" :error="emailError" required>
        <UiInput v-model="email" type="email" autocomplete="off" :placeholder="t('members.emailPlaceholder')" data-testid="invite-email" />
      </UiFormField>
      <UiFormField :label="t('members.role')" :hint="t('members.inviteRoleHint')">
        <UiSelect v-model="roleId" :options="roleOptions" data-testid="invite-role" />
      </UiFormField>
      <AdminRoleMenuPreview v-if="chosenRole" :permissions="chosenRole.permissions" />
    </form>
    <template #footer>
      <template v-if="created">
        <UiButton variant="outline" data-testid="invite-another" @click="reset">
          <UserPlus class="size-4" /> {{ t("members.inviteAnother") }}
        </UiButton>
        <UiButton @click="emit('close')">{{ t("members.inviteDone") }}</UiButton>
      </template>
      <template v-else>
        <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
        <UiButton type="submit" form="invite-member-form" :loading="inviting" data-testid="invite-submit">{{ t("members.createInvite") }}</UiButton>
      </template>
    </template>
  </UiModal>
</template>
