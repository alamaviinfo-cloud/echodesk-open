<script setup lang="ts">
import { Link2, MailPlus, Send, X } from "lucide-vue-next";
import type { Invitation } from "~/types";
import { roleDisplayName } from "~/utils/permissions";

// Invitations nobody has accepted yet: e-mail them again (a new link; the old one stops) or revoke them. Their links
// are never listed: the token lives only in the e-mail. `canRevoke` is members.invite, which also allows resending.
// `canRenewLink`: owner or Admin only (the server checks it too) — a fresh link to copy, without an e-mail.
// Each row carries `data-echo-id`: the invitation just sent lands with the shared success echo (`camAnnounce`).
defineProps<{ invitations: Invitation[]; canRevoke: boolean; canRenewLink?: boolean }>();
const emit = defineEmits<{ revoke: [invitation: Invitation]; resend: [invitation: Invitation]; renewLink: [invitation: Invitation] }>();

const { t } = useI18n();
const fmt = useFormat();
</script>

<template>
  <UiCard class="mb-6 overflow-hidden" data-testid="pending-invitations">
    <div class="flex items-center gap-2 border-b border-border px-5 py-3">
      <MailPlus class="size-4 text-primary-600" aria-hidden="true" />
      <h2 class="text-sm font-semibold">{{ t("members.pendingInvitations") }}</h2>
      <span class="rounded-full bg-slate-100 px-2 text-xs font-medium tabular-nums text-slate-700">{{ invitations.length }}</span>
    </div>
    <ul class="divide-y divide-border">
      <li v-for="inv in invitations" :key="inv.id" class="flex flex-wrap items-center gap-x-4 gap-y-1 px-5 py-3" :data-echo-id="inv.id" data-testid="pending-invitation">
        <div class="min-w-0 flex-1">
          <p class="truncate text-sm font-medium">{{ inv.email }}</p>
          <p class="text-xs text-slate-600">
            <template v-if="inv.role_name">{{ roleDisplayName(inv.role_name, t, inv.role_is_system) }} · </template>
            <template v-if="inv.invited_by_name">{{ t("members.invitedBy", { name: inv.invited_by_name }) }} · </template>
            {{ t("members.inviteExpiresRelative", { when: fmt.relative(inv.expires_at) }) }}
          </p>
        </div>
        <div class="flex items-center gap-1">
          <UiIconButton
            v-if="canRevoke"
            size="sm"
            :label="t('auth.invitations.resend', { email: inv.email })"
            data-testid="invitation-resend"
            @click="emit('resend', inv)"
          >
            <Send class="size-4" />
          </UiIconButton>
          <UiIconButton
            v-if="canRenewLink"
            size="sm"
            :label="t('members.newLinkFor', { email: inv.email })"
            data-testid="invitation-new-link"
            @click="emit('renewLink', inv)"
          >
            <Link2 class="size-4" />
          </UiIconButton>
          <UiIconButton
            v-if="canRevoke"
            size="sm"
            variant="danger"
            :label="t('members.revokeInvite', { email: inv.email })"
            data-testid="invitation-revoke"
            @click="emit('revoke', inv)"
          >
            <X class="size-4" />
          </UiIconButton>
        </div>
      </li>
    </ul>
  </UiCard>
</template>
