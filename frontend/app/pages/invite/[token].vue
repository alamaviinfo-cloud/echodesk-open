<script setup lang="ts">
import { useInviteSignIn } from "~/composables/useInviteSignIn";
import type { Charity, InvitationPreview, UserPermissions } from "~/types";
import { roleDisplayName } from "~/utils/permissions";

// Public: people open this from the link an administrator shared with them.
definePageMeta({ layout: "auth" });

const { t } = useI18n();
const api = useApi();
const auth = useAuth();
const charity = useCharity();
const myCharities = useMyCharities();
const toast = useToast();
const route = useRoute();
const currentUser = useCurrentUser();
const signInWithAccount = useInviteSignIn();
usePageTitle(computed(() => t("invite.title")));

const token = String(route.params.token ?? "");
const invitation = ref<InvitationPreview | null>(null);
const loading = ref(true);
const notFound = ref(false);
const loadFailed = ref(false);
const accepting = ref(false);
const acceptError = ref("");

// The session is known only in the browser, so everything below renders after mount (no SSR mismatch).
const signedIn = computed(() => auth.isAuthenticated.value);

async function load() {
  loading.value = true;
  loadFailed.value = false;
  try {
    invitation.value = await api.get<InvitationPreview>(`/charities/invitations/${token}`);
    mode.value = invitation.value.has_account ? "signin" : "register";
  } catch (err) {
    if ((err as { status?: number }).status === 404) notFound.value = true;
    else loadFailed.value = true;
  } finally {
    loading.value = false;
  }
  if (signedIn.value) await currentUser.ensure();
}

onMounted(load);

async function accept() {
  acceptError.value = "";
  accepting.value = true;
  try {
    const { charity_id } = await api.post<{ status: string; charity_id: string }>(`/charities/invitations/${token}/accept`, {});
    const [joined, permissions] = await Promise.all([
      api.get<Charity>(`/charities/${charity_id}`),
      api.get<UserPermissions>(`/rbac/charities/${charity_id}/my-permissions`),
    ]);
    myCharities.forget();
    charity.setCurrent(joined);
    charity.setPermissions(permissions);
    toast.success(t("invite.accepted", { charity: joined.name }));
    await navigateTo("/today");
  } catch (err) {
    acceptError.value = api.resolveError(err);
  } finally {
    accepting.value = false;
  }
}

const signingIn = ref(false);
const signInError = ref("");
const mode = ref<"signin" | "register">("register");
const registering = ref(false);
const registerError = ref("");

async function register(payload: { first_name: string; last_name: string; password: string }) {
  registerError.value = "";
  registering.value = true;
  try {
    const tokens = await api.post<{
      access_token: string;
      refresh_token: string;
      access_token_expires: string;
      refresh_token_expires: string;
      charity_id: string | null;
    }>(`/charities/invitations/${token}/register`, payload);
    const { charity_id: _charityId, ...authTokens } = tokens;
    auth.setTokens(authTokens);
    await currentUser.refresh();
    if (tokens.charity_id) {
      const [joined, permissions] = await Promise.all([
        api.get<Charity>(`/charities/${tokens.charity_id}`),
        api.get<UserPermissions>(`/rbac/charities/${tokens.charity_id}/my-permissions`),
      ]);
      myCharities.forget();
      charity.setCurrent(joined);
      charity.setPermissions(permissions);
      toast.success(t("invite.accepted", { charity: joined.name }));
    }
    await navigateTo("/today");
  } catch (err) {
    const status = (err as { status?: number }).status;
    if (status === 409) {
      // An account with this e-mail exists: signing in is the way.
      mode.value = "signin";
      signInError.value = api.resolveError(err);
    } else {
      registerError.value = api.resolveError(err);
    }
  } finally {
    registering.value = false;
  }
}

async function signIn(email: string, password: string) {
  signInError.value = "";
  signingIn.value = true;
  try {
    const problem = await signInWithAccount(email, password);
    if (problem !== "") {
      signInError.value = problem ?? "";
      return;
    }
    await currentUser.refresh();
    await accept();
  } catch {
    signInError.value = t("errors.network");
  } finally {
    signingIn.value = false;
  }
}

function switchAccount() {
  auth.logout();
  charity.clear();
  currentUser.user.value = null;
  acceptError.value = "";
}

const inviteLine = computed(() => {
  const inv = invitation.value;
  if (!inv) return "";
  const name = inv.invited_by_name;
  const role = inv.role_name ? roleDisplayName(inv.role_name, t, inv.role_is_system) : "";
  if (name && role) return t("invite.invitedAsRole", { name, role });
  if (name) return t("invite.invitedBy", { name });
  // The first owner is invited by the setup command, not by a person.
  return role ? t("invite.yourRole", { role }) : "";
});

const statusMessage = computed(() => {
  const status = invitation.value?.status;
  return status && status !== "pending" ? t(`invite.status.${status}`) : "";
});
</script>

<template>
  <UiCard class="p-6 sm:p-8" data-testid="invite-page">
    <div v-if="loading" class="space-y-3" aria-busy="true">
      <UiSkeleton class="h-6 w-2/3" />
      <UiSkeleton class="h-4 w-full" />
      <UiSkeleton class="h-10 w-full" />
    </div>

    <UiErrorState v-else-if="loadFailed" compact @retry="load" />

    <div v-else-if="notFound || !invitation" class="cam-auth-state" data-testid="invite-not-found">
      <UiStatusRing family="closed" class="cam-auth-ring cam-state--closed" />
      <h1 class="cam-auth-title">{{ t("invite.notFoundTitle") }}</h1>
      <p class="cam-auth-lede">{{ t("invite.notFoundBody") }}</p>
    </div>

    <template v-else>
      <div class="cam-auth-head">
        <h1 class="cam-auth-title">{{ t("invite.heading", { charity: invitation.charity_name }) }}</h1>
        <p class="cam-auth-lede">{{ inviteLine }}</p>
        <p class="mt-1 text-xs text-slate-600">{{ t("invite.sentTo", { email: invitation.email_hint }) }}</p>
      </div>

      <p v-if="statusMessage" class="rounded-xl bg-amber-50 px-4 py-3 text-center text-sm text-amber-900" role="status" data-testid="invite-status">
        {{ statusMessage }}
      </p>

      <template v-else-if="signedIn">
        <p class="mb-4 text-center text-sm text-slate-700">
          {{ t("invite.signedInAs", { email: currentUser.user.value?.email || "—" }) }}
        </p>
        <p v-if="acceptError" class="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700" role="alert" data-testid="invite-error">{{ acceptError }}</p>
        <UiButton class="w-full" size="lg" :loading="accepting" data-testid="invite-accept" @click="accept">{{ t("invite.accept") }}</UiButton>
        <UiButton variant="ghost" size="sm" class="mt-2 w-full" @click="switchAccount">{{ t("invite.switchAccount") }}</UiButton>
      </template>

      <template v-else>
        <p v-if="mode === 'signin'" class="mb-4 text-sm text-slate-700">{{ t("invite.signInPrompt") }}</p>
        <p v-if="acceptError" class="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700" role="alert" data-testid="invite-error">{{ acceptError }}</p>
        <template v-if="mode === 'signin'">
          <AdminInviteSignInForm :loading="signingIn" :error="signInError" @submit="signIn" />
          <div class="mt-2 text-end">
            <NuxtLink
              to="/auth/forgot-password"
              class="inline-flex items-center text-sm font-medium text-primary-700 hover:underline [@media(pointer:coarse)]:min-h-[44px]"
              data-testid="invite-forgot-password"
            >
              {{ t("auth.forgotPassword") }}
            </NuxtLink>
          </div>
        </template>
        <AdminInviteRegisterForm
          v-else
          :loading="registering"
          :error="registerError"
          :email-hint="invitation.email_hint"
          @submit="register"
        />
        <div class="mt-4 border-t border-border pt-4 text-center">
          <UiButton variant="link" size="sm" data-testid="invite-toggle-mode" @click="mode = mode === 'signin' ? 'register' : 'signin'">
            {{ mode === "signin" ? t("invite.noAccountCta") : t("invite.haveAccountCta") }}
          </UiButton>
        </div>
      </template>
    </template>
  </UiCard>
</template>
