<script setup lang="ts">
import { ref, watch } from "vue";
import { AlertTriangle, Plus, Undo2 } from "lucide-vue-next";
import type { OrphanConsent } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";
import OrphanConsentModal, { type ChildBirth } from "~/components/orphans/OrphanConsentModal.vue";

// Consents: one record per purpose (registration and support, image use, transfer abroad): who gave it, the child's own say by age band, how, in which language and text version, and why the
// band may be wrong (`assent_warning`). A withdrawal keeps the record and says when and why.
const props = defineProps<{ orphanId: string; canEdit: boolean; birth?: ChildBirth }>();
const emit = defineEmits<{ changed: [] }>();

const { t } = useI18n();
const fmt = useFormat();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const orphans = useOrphans();
const items = ref<OrphanConsent[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const adding = ref(false);

async function load() {
  state.value = items.value.length ? "ready" : "loading";
  try {
    items.value = await orphans.consents(props.orphanId);
    state.value = "ready";
  } catch (err) {
    error.value = api.resolveError(err);
    state.value = "error";
  }
}
watch(() => props.orphanId, () => { items.value = []; void load(); }, { immediate: true });

function changed() {
  adding.value = false;
  emit("changed");
  void load();
}

async function withdraw(consent: OrphanConsent) {
  const reason = await dialog.prompt({ message: t("orphans.consents.withdrawPrompt"), confirmText: t("orphans.consents.withdraw") });
  if (reason === null) return;
  try {
    await orphans.withdrawConsent(props.orphanId, consent.id, reason.trim());
    toast.success(t("orphans.consents.withdrawn"));
    changed();
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

const line = (c: OrphanConsent) => [
  [t(`orphans.legalRep.${c.given_by_type}`), c.given_by_name].filter(Boolean).join(": "),
  t(`orphans.consents.methods.${c.method}`) + (c.witness_name ? ` (${t("orphans.consents.witness")}: ${c.witness_name})` : ""),
  t(`orphans.consents.assents.${c.child_assent}`) + (c.child_age_band ? ` (${t(`orphans.consents.bands.${c.child_age_band}`)})` : ""),
  [c.language, c.text_version].filter(Boolean).join(" · "),
].filter(Boolean).join(" · ");
const dates = (c: OrphanConsent) => [
  fmt.date(c.given_on),
  c.valid_until ? t("orphans.documents.validUntil", { date: fmt.date(c.valid_until) }) : "",
  c.withdrawn_at ? t("orphans.consents.withdrawnOn", { date: fmt.date(c.withdrawn_at) }) + (c.withdrawal_reason ? ` (${c.withdrawal_reason})` : "") : "",
].filter(Boolean).join(" · ");
</script>

<template>
  <UiSection :title="t('orphans.consents.title')" :description="t('orphans.consents.intro')" flush data-testid="orphan-consents-tab">
    <template v-if="canEdit" #action>
      <UiButton size="sm" variant="outline" data-testid="consent-add" @click="adding = true"><Plus class="size-4" aria-hidden="true" /> {{ t("orphans.consents.add") }}</UiButton>
    </template>
    <UiSkeletonList v-if="state === 'loading'" :rows="3" variant="list" />
    <UiErrorState v-else-if="state === 'error'" compact :message="error" @retry="load" />
    <p v-else-if="!items.length" class="text-v2-body-sm text-v2-muted">{{ t("orphans.consents.empty") }}</p>
    <ul v-else class="divide-y divide-v2-border rounded-v2-md border border-v2-border">
      <li v-for="c in items" :key="c.id" class="flex flex-wrap items-start justify-between gap-v2-8 p-v2-12" :data-testid="`consent-${c.id}`">
        <div class="min-w-0 space-y-v2-4">
          <p class="flex flex-wrap items-center gap-v2-8 font-v2-strong text-v2-strong">
            {{ t(`orphans.consentPurposes.${c.purpose}`) }}
            <UiStatusBadge :family="c.in_force ? 'done' : 'closed'" :label="c.in_force ? t('orphans.consents.inForce') : t('orphans.consents.notInForce')" />
          </p>
          <p class="text-v2-caption text-v2-muted">{{ line(c) }}</p>
          <p class="text-v2-caption text-v2-muted">{{ dates(c) }}</p>
          <p v-if="c.assent_warning" class="flex items-start gap-v2-4 text-v2-caption text-v2-waiting" data-testid="consent-warning">
            <AlertTriangle class="mt-0.5 size-3.5 shrink-0" aria-hidden="true" /> {{ t(`orphans.consents.warnings.${c.assent_warning}`) }}
          </p>
          <p v-if="c.reask" class="flex items-start gap-v2-4 text-v2-caption text-v2-waiting" data-testid="consent-reask">
            <AlertTriangle class="mt-0.5 size-3.5 shrink-0" aria-hidden="true" /> {{ t("orphans.consents.reask") }}
          </p>
        </div>
        <UiButton v-if="canEdit && !c.withdrawn_at" size="sm" variant="ghost" data-testid="consent-withdraw" @click="withdraw(c)"><Undo2 class="size-4" aria-hidden="true" /> {{ t("orphans.consents.withdraw") }}</UiButton>
      </li>
    </ul>
    <OrphanConsentModal v-if="adding" :orphan-id="orphanId" :birth="birth" @saved="changed" @close="adding = false" />
  </UiSection>
</template>
