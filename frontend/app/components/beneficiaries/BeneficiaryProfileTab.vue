<script setup lang="ts">
import { Lock } from "lucide-vue-next";
import type { Beneficiary, Distribution } from "~/types";
import type { FieldSaver } from "~/composables/useRecordFieldSave";
import BeneficiaryProfileFacts from "~/components/beneficiaries/BeneficiaryProfileFacts.vue";
import RecordFact from "~/components/record/RecordFact.vue";

const props = defineProps<{
  charityId: string;
  beneficiary: Beneficiary;
  distributions: Distribution[];
  canEdit: boolean;
  /** Saves one field in place (the page's `useRecordFieldSave`). */
  saveField?: FieldSaver;
}>();

// Literal class names, so the Tailwind scan finds them: a fact is a quiet label over (or beside) its value.
const ROW = "flex items-baseline gap-v2-16 border-b border-v2-border py-v2-12";
const TERM = "w-32 shrink-0 text-v2-body-sm text-v2-muted";
const VALUE = "min-w-0 text-v2-body text-v2-strong";

const { t } = useI18n();
const fmt = useFormat();
const charity = useCharity();
// Case notes hold the most sensitive details; the API refuses them without this permission.
const canSeeCaseNotes = computed(() => charity.hasPermission("beneficiaries.view_sensitive"));

const isArchived = computed(() => props.beneficiary.status === "archived");

const aidSummary = computed(() => {
  const byCurrency: Record<string, number> = {};
  let last: string | null = null;
  for (const d of props.distributions) {
    if (d.value !== null) {
      const code = d.currency_code || "";
      byCurrency[code] = (byCurrency[code] ?? 0) + d.value;
    }
    if (d.distributed_at && (!last || d.distributed_at > last)) last = d.distributed_at;
  }
  return { count: props.distributions.length, byCurrency, last };
});

// Notes are sensitive: a value the server hid is never offered for editing.
const canEditNotes = computed(() => props.canEdit && !!props.saveField && !props.beneficiary.sensitive_hidden);
</script>

<template>
  <!-- Plain sections on the sheet (no cards), the short facts as an aside behind a hairline. -->
  <div class="space-y-10">
    <p
      v-if="beneficiary.sensitive_hidden"
      class="flex items-start gap-v2-8 rounded-v2-md bg-v2-subtle px-v2-16 py-v2-12 text-v2-body-sm text-v2-text"
      role="note"
      data-testid="sensitive-hidden-note"
    >
      <Lock class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("beneficiaries.sensitiveHiddenNote") }}
    </p>
    <div class="grid grid-cols-1 items-start gap-10 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)] lg:gap-x-16">
      <div class="min-w-0 space-y-10">
        <UiSection :title="t('beneficiaries.tabProfile')" flush>
          <BeneficiaryProfileFacts :beneficiary="beneficiary" group="profile" :can-edit="canEdit" :save-field="saveField" />
        </UiSection>

        <!-- Case notes timeline -->
        <UiSection v-if="canSeeCaseNotes" :title="t('beneficiaries.notesTitle')" flush data-testid="case-notes">
          <BeneficiaryNotes :charity-id="charityId" :beneficiary-id="beneficiary.id" />
        </UiSection>

        <UiSection v-if="isArchived" :title="t('beneficiaries.archiveReason')" flush data-testid="archive-card">
          <p class="whitespace-pre-line text-v2-body text-v2-text">{{ beneficiary.leaved_reason || t("beneficiaries.noArchiveReason") }}</p>
          <p v-if="beneficiary.leaved_at" class="mt-v2-4 text-v2-body-sm text-v2-muted">{{ fmt.date(beneficiary.leaved_at) }}</p>
        </UiSection>

        <UiSection v-if="beneficiary.notes || canEditNotes" :title="t('beneficiaries.notes')" flush data-testid="beneficiary-notes">
          <dl>
            <RecordFact
              :label="t('beneficiaries.notes')"
              term-class="sr-only"
              value-class="text-v2-body text-v2-text"
              :display="beneficiary.notes"
              :value="beneficiary.notes"
              type="textarea"
              :editable="canEditNotes"
              :save="(value: string) => saveField!('notes', value, t('beneficiaries.notes'))"
            />
          </dl>
        </UiSection>
      </div>

      <aside class="min-w-0 space-y-10 lg:border-s lg:border-v2-border lg:ps-10">
        <UiSection :title="t('beneficiaries.identity')" flush>
          <BeneficiaryProfileFacts :beneficiary="beneficiary" group="identity" :can-edit="canEdit" :save-field="saveField" />
        </UiSection>

        <!-- Aid summary -->
        <UiSection :title="t('beneficiaries.aidSummary')" flush>
          <dl>
            <div :class="ROW">
              <dt :class="TERM">{{ t("beneficiaries.totalDistributions") }}</dt>
              <dd class="font-medium tabular-nums" :class="VALUE">{{ fmt.number(aidSummary.count) }}</dd>
            </div>
            <div :class="ROW">
              <dt :class="TERM">{{ t("beneficiaries.totalValue") }}</dt>
              <dd v-if="!Object.keys(aidSummary.byCurrency).length" :class="VALUE">—</dd>
              <dd v-else class="tabular-nums" :class="VALUE">
                <span v-for="(total, code) in aidSummary.byCurrency" :key="code" class="block">{{ fmt.money(total, code || null) }}</span>
              </dd>
            </div>
            <div :class="ROW">
              <dt :class="TERM">{{ t("beneficiaries.lastAid") }}</dt>
              <dd :class="VALUE">{{ fmt.date(aidSummary.last) }}</dd>
            </div>
          </dl>
        </UiSection>
      </aside>
    </div>
  </div>
</template>
