<script setup lang="ts">
import type { Beneficiary } from "~/types";

/** The people of a household on its record page: name, relation and age, each opening the person. */
defineProps<{ members: Beneficiary[] }>();
const { t, te } = useI18n();

// A person added from an assessment roster carries the roster's relation code ("child"); typed relations stay as typed.
function relation(member: Beneficiary): string {
  if (member.is_head) return t("people.facts.householdHead");
  if (!member.relation) return "";
  const key = `assessments.choices.member_relation.${member.relation}`;
  return te(key) ? t(key) : member.relation;
}
</script>

<template>
  <UiSection :title="t('beneficiaries.householdRecord.members')" flush data-testid="household-members">
    <p v-if="!members.length" class="text-v2-body-sm text-v2-muted">{{ t("beneficiaries.householdRecord.noMembers") }}</p>
    <ul v-else class="divide-y divide-v2-border">
      <li v-for="member in members" :key="member.id" class="flex items-baseline gap-v2-12 py-v2-12" data-testid="household-member">
        <NuxtLink :to="`/beneficiaries/${member.id}`" class="min-w-0 truncate text-v2-body text-v2-brand-text hover:underline">{{ member.full_name }}</NuxtLink>
        <span v-if="relation(member)" class="text-v2-body-sm text-v2-muted">{{ relation(member) }}</span>
        <span v-if="member.age !== null" class="ms-auto text-v2-body-sm text-v2-muted">
          {{ t("beneficiaries.age") }} <span v-if="member.age_estimated" aria-hidden="true">~</span>{{ member.age }}
        </span>
      </li>
    </ul>
  </UiSection>
</template>
