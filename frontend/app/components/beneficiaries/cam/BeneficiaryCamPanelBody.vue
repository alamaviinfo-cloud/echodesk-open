<script setup lang="ts">
import { computed } from "vue";
import PanelFacts, { type PanelFact } from "~/components/PanelFacts.vue";
import BeneficiaryStatusBadge from "~/components/beneficiaries/BeneficiaryStatusBadge.vue";
import BeneficiaryNotes from "~/components/beneficiaries/BeneficiaryNotes.vue";
import BeneficiaryDistributions from "~/components/beneficiaries/BeneficiaryDistributions.vue";
import BeneficiaryFeedback from "~/components/beneficiaries/BeneficiaryFeedback.vue";
import type { Beneficiary } from "~/types";

/**
 * The person panel's flow: status ring and code, the facts (a withheld value is the locked "Hidden" pill, never "—"),
 * case notes only with `view_sensitive` (the API refuses them otherwise), distributions and feedback.
 */
const props = defineProps<{ charityId: string; beneficiary: Beneficiary }>();

const { t, te } = useI18n();
const charity = useCharity();
const canEdit = computed(() => charity.hasPermission("beneficiaries.edit"));
const canSeeCaseNotes = computed(() => charity.hasPermission("beneficiaries.view_sensitive"));

function label(prefix: string, value: string | undefined | null): string {
  if (!value || value === "none") return "—";
  const key = `beneficiaries.${prefix}_${value}`;
  return te(key) ? t(key) : value;
}

const facts = computed<PanelFact[]>(() => {
  const b = props.beneficiary;
  const hidden = !!b.sensitive_hidden;
  return [
    { key: "gender", label: t("beneficiaries.gender"), value: label("g", b.gender) },
    { key: "vulnerability", label: t("beneficiaries.vulnerability"), value: hidden ? "" : label("vuln", b.vulnerability), hidden },
    { key: "community", label: t("beneficiaries.community"), value: b.community || "—" },
    { key: "phone", label: t("beneficiaries.phone"), value: hidden ? "" : b.phone || "—", hidden },
  ];
});
</script>

<template>
  <div class="space-y-v2-24">
    <div class="flex flex-wrap items-center gap-x-v2-12 gap-y-v2-4 text-v2-body-sm text-v2-muted">
      <BeneficiaryStatusBadge :status="beneficiary.status" />
      <span class="font-mono tabular-nums">{{ beneficiary.code }}</span>
      <span v-if="beneficiary.is_head">{{ t("beneficiaries.head") }}</span>
    </div>
    <PanelFacts :facts="facts" />

    <section v-if="canSeeCaseNotes" data-testid="beneficiary-cam-notes">
      <h3 class="mb-v2-8 text-v2-body-sm font-v2-strong text-v2-text">{{ t("beneficiaries.notesTitle") }}</h3>
      <BeneficiaryNotes :charity-id="charityId" :beneficiary-id="beneficiary.id" />
    </section>

    <section>
      <h3 class="mb-v2-8 text-v2-body-sm font-v2-strong text-v2-text">{{ t("beneficiaries.distributions") }}</h3>
      <BeneficiaryDistributions :charity-id="charityId" :beneficiary-id="beneficiary.id" :can-edit="canEdit" compact />
    </section>

    <section>
      <h3 class="mb-v2-8 text-v2-body-sm font-v2-strong text-v2-text">{{ t("beneficiaries.feedback") }}</h3>
      <BeneficiaryFeedback :charity-id="charityId" :beneficiary-id="beneficiary.id" :can-edit="canEdit" />
    </section>
  </div>
</template>
