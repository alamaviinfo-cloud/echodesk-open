<script setup lang="ts">
import { computed } from "vue";
import type { OrphanDetail } from "~/types/orphans";
import { problemFamily, statusFamily } from "~/utils/orphans";
import { ageText } from "~/utils/date";

// The household (siblings are its other files) and the
// file's open items: documents that are missing, expired or expiring, and consents still to take.
const props = defineProps<{ orphan: OrphanDetail }>();

const { t } = useI18n();
const fmt = useFormat();
const place = computed(() => {
  const o = props.orphan;
  const size = o.household_family_size ? t("orphans.summary.familySize", { n: fmt.number(o.household_family_size) }) : "";
  return [[o.household_district, o.city].filter(Boolean).join(", "), o.household_address, size].filter(Boolean).join(" · ");
});
const open = computed(() => props.orphan.open_documents.length + props.orphan.open_consents.length);
</script>

<template>
  <UiSection :title="t('orphans.summary.household')" data-testid="orphan-household">
    <p class="mb-v2-8 text-v2-body-sm text-v2-muted">
      {{ [orphan.household_code, t("orphans.new.members", { n: orphan.household_members }, orphan.household_members)].join(" · ") }}
    </p>
    <p v-if="place" class="mb-v2-8 text-v2-body-sm text-v2-text" data-testid="orphan-household-place">{{ place }}</p>
    <p v-if="!orphan.siblings.length" class="text-v2-body-sm text-v2-muted">{{ t("orphans.summary.noSiblings") }}</p>
    <ul v-else class="divide-y divide-v2-border rounded-v2-md border border-v2-border" data-testid="orphan-siblings">
      <li v-for="s in orphan.siblings" :key="s.id" class="flex flex-wrap items-center justify-between gap-v2-8 p-v2-12">
        <NuxtLink :to="`/orphans/${s.id}`" class="min-w-0 font-v2-strong text-v2-brand-text hover:underline">
          {{ s.full_name }} <span class="font-mono text-v2-caption text-v2-muted">{{ s.file_number }}</span>
        </NuxtLink>
        <span class="flex flex-wrap gap-v2-4">
          <span v-if="s.age !== null" class="text-v2-caption text-v2-muted">{{ t("orphans.new.age", { n: ageText(s.age, s.age_estimated) }) }}</span>
          <UiStatusBadge :family="statusFamily(s.status)" :label="t(`orphans.statuses.${s.status}`)" />
        </span>
      </li>
    </ul>
    <h3 class="mb-v2-8 mt-v2-16 text-v2-body font-v2-strong">{{ t("orphans.openItems.title") }}</h3>
    <p v-if="!open" class="text-v2-body-sm text-v2-muted" data-testid="orphan-nothing-open">{{ t("orphans.openItems.none") }}</p>
    <div v-else class="flex flex-wrap gap-v2-4" data-testid="orphan-open-list">
      <UiStatusBadge
        v-for="doc in orphan.open_documents"
        :key="doc.doc_type"
        :family="problemFamily(doc.problem)"
        :label="`${t(`orphans.docTypes.${doc.doc_type}`)}: ${t(`orphans.docProblems.${doc.problem}`)}${doc.valid_until ? ` (${fmt.date(doc.valid_until)})` : ''}`"
      />
      <UiStatusBadge
        v-for="purpose in orphan.open_consents"
        :key="purpose"
        family="waiting"
        :label="t('orphans.openItems.consentMissing', { purpose: t(`orphans.consentPurposes.${purpose}`) })"
      />
    </div>
  </UiSection>
</template>
