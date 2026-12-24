<script setup lang="ts">
import { computed, ref } from "vue";
import { Link2, UserPlus } from "lucide-vue-next";
import type { AssessmentDetail, AssessmentMember, MatchStatus } from "~/types/assessments";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";
import { useHouseholdMembers } from "~/composables/useHouseholdMembers";
import { candidateLabel } from "~/utils/assessments/form";
import type { StatusFamily } from "~/utils/status";

/**
 * The roster of a saved version with each row's link to a person. A row "in review" (a similar person exists, so
 * nobody was created; or nobody to name: its person was removed from the register, or it is unclear who it is) is
 * decided here, on the newest version only: link it to one of the candidates or make a new person.
 */
const props = defineProps<{ detail: AssessmentDetail }>();
const emit = defineEmits<{ changed: [] }>();
const { t } = useI18n();
const toast = useToast();
const charity = useCharity();
const assessments = useAssessmentsApi();
const registry = useHouseholdMembers(computed(() => props.detail.household.id));
const busy = ref<string | null>(null);
const hidden = computed(() => props.detail.hidden.includes("sensitive"));
// Only the newest version's rows are decided (the server refuses older ones with `stale_version`).
const canResolve = computed(() => props.detail.is_latest && (charity.hasPermission("assessments.collect") || charity.hasPermission("assessments.manage")));
const FAMILY: Record<MatchStatus, StatusFamily> = { linked: "done", created: "active", review: "problem" };

const name = (m: AssessmentMember) => [m.given_name, m.family_name].filter(Boolean).join(" ") || "—";
const facts = (m: AssessmentMember) => [
  m.birth_year ? String(m.birth_year) : "",
  m.gender ? t(`assessments.choices.gender.${m.gender}`) : "",
  m.relation ? t(`assessments.choices.member_relation.${m.relation}`) : "",
  m.school_work ? t(`assessments.choices.school_work.${m.school_work}`) : "",
].filter(Boolean).join(" · ");
const candidateName = (member: AssessmentMember, id: string, index: number) =>
  candidateLabel(member.candidates, id, registry.nameOf) || t("assessments.roster.candidateN", { n: index + 1 });

async function resolve(member: AssessmentMember, action: "link" | "create", beneficiaryId?: string) {
  busy.value = member.id;
  try {
    await assessments.resolveMember(props.detail.id, member.id, action === "link" ? { action, beneficiary_id: beneficiaryId } : { action });
    toast.success(t(action === "link" ? "assessments.roster.linked" : "assessments.roster.created"));
    emit("changed");
  } catch (err) {
    toast.error(assessments.resolveError(err));
  } finally {
    busy.value = null;
  }
}
</script>

<template>
  <p v-if="hidden" class="text-sm" data-testid="assessment-hidden-members"><UiHiddenValue :label="t('assessments.detail.hidden.sensitive')" /></p>
  <p v-else-if="!detail.members.length" class="text-sm text-v2-muted">{{ t("assessments.roster.none") }}</p>
  <div v-else class="space-y-v2-8">
    <!-- The same line for every household, so it says nothing about this one. -->
    <p v-if="detail.links_hidden" class="text-v2-body-sm text-v2-muted" data-testid="roster-links-hidden">{{ t("assessments.roster.linksHidden") }}</p>
    <ol class="divide-y divide-border rounded-v2-md border border-v2-border" data-testid="assessment-roster-view">
      <li v-for="member in detail.members" :key="member.id" class="space-y-v2-8 px-v2-12 py-v2-8">
        <div class="flex flex-wrap items-center gap-v2-8">
          <NuxtLink v-if="member.beneficiary_id && registry.allowed.value" :to="`/beneficiaries/${member.beneficiary_id}`" class="font-medium underline-offset-2 hover:underline">{{ name(member) }}</NuxtLink>
          <span v-else class="font-medium">{{ name(member) }}</span>
          <span class="text-sm text-v2-muted">{{ facts(member) }}</span>
          <UiStatusBadge v-if="member.match_status" class="ms-auto" :family="FAMILY[member.match_status]" :label="t(`assessments.roster.match.${member.match_status}`)" />
        </div>
        <p v-if="member.needs.length" class="text-sm">
          <span class="text-v2-muted">{{ t("assessments.fields.needs") }}:</span>
          {{ member.needs.map((key) => t(`assessments.choices.empowerment.${key}`)).join(", ") }}<template v-if="member.vocational_field"> ({{ member.vocational_field }})</template>
        </p>
        <div v-if="member.match_status === 'review' && canResolve" class="space-y-v2-8 rounded-v2-md bg-v2-subtle p-v2-8" :data-testid="`roster-review-${member.id}`">
          <p class="text-sm">{{ t(member.candidate_ids.length ? "assessments.roster.reviewText" : "assessments.roster.reviewNobody") }}</p>
          <div class="flex flex-wrap gap-v2-8">
            <UiButton v-for="(id, index) in member.candidate_ids" :key="id" size="sm" variant="outline" :loading="busy === member.id" @click="resolve(member, 'link', id)">
              <Link2 class="size-4" aria-hidden="true" /> {{ t("assessments.roster.linkTo", { name: candidateName(member, id, index) }) }}
            </UiButton>
            <UiButton size="sm" variant="outline" :loading="busy === member.id" @click="resolve(member, 'create')">
              <UserPlus class="size-4" aria-hidden="true" /> {{ t("assessments.roster.createNew") }}
            </UiButton>
          </div>
        </div>
      </li>
    </ol>
  </div>
</template>
