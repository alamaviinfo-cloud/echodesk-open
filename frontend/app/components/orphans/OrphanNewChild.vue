<script setup lang="ts">
import { computed, nextTick, ref, useId, watch } from "vue";
import type { DuplicateCandidate, HouseholdMember } from "~/types/orphans";
import type { NewOrphanDraft } from "~/utils/orphanCreate";
import { GENDERS, choiceOptions } from "~/utils/orphans";
import { ageText } from "~/utils/date";
import { useOrphans } from "~/composables/useOrphans";
import OrphanDuplicateList from "~/components/orphans/OrphanDuplicateList.vue";

// Step 2: the child — a person already in the household (a file is opened for them) or a new child. The duplicate
// guard's candidates (asked by the page before moving on) show here. The household head is not offered as the child
// when an adult; `tried` (Next refused this step) shows what is missing at the field itself and focuses it.
const props = defineProps<{ candidates: DuplicateCandidate[]; tried?: boolean }>();
const emit = defineEmits<{ confirm: [] }>();
const draft = defineModel<NewOrphanDraft>("draft", { required: true });

const { t } = useI18n();
const fmt = useFormat();
const orphans = useOrphans();
const members = ref<HouseholdMember[]>([]);
// Radios and the box name themselves with their words (a person's name, birth date and age as the description).
const uid = useId();
const loading = ref(false);

watch(() => (draft.value.householdMode === "existing" ? draft.value.household?.id : null), async (id) => {
  members.value = [];
  if (!id) return;
  loading.value = true;
  // An adult (or unknown-age) head is the parent or caregiver; a minor head (a child-headed household) stays a choice.
  members.value = (await orphans.householdMembers(id).catch(() => [])).filter((m) => !m.is_head || (m.age !== null && m.age < 18));
  loading.value = false;
}, { immediate: true });

function pick(member: HouseholdMember | null) {
  draft.value.childMode = member ? "existing" : "new";
  draft.value.member = member;
  draft.value.duplicatesConfirmed = false;
}

function usePerson(candidate: DuplicateCandidate) {
  const [first = "", ...rest] = candidate.full_name.split(" ");
  pick({ id: candidate.beneficiary_id, full_name: candidate.full_name, first_name: first, last_name: rest.join(" "), gender: "", date_of_birth: candidate.birth_date, age: null, relation: "" });
}

const root = ref<HTMLElement | null>(null);
const nameMissing = computed(() => !!props.tried && draft.value.childMode === "new" && !draft.value.child.first_name.trim());
const memberMissing = computed(() => !!props.tried && draft.value.childMode === "existing" && !draft.value.member);
watch(() => props.tried, (tried) => tried && void nextTick(() => root.value?.querySelector<HTMLElement>(nameMissing.value ? "[data-testid=child-first-name]" : "input[name=child]")?.focus()));

watch(() => [draft.value.child.first_name, draft.value.child.last_name, draft.value.child.date_of_birth], () => (draft.value.duplicatesConfirmed = false));
</script>

<template>
  <div ref="root" class="space-y-v2-16" data-testid="orphan-new-child">
    <UiSkeletonList v-if="loading" :rows="2" variant="list" />
    <fieldset v-else-if="members.length" class="space-y-v2-8">
      <legend class="mb-v2-8 text-v2-body-sm font-v2-strong">{{ t("orphans.new.pickMember") }}</legend>
      <p v-if="memberMissing" class="text-v2-body-sm text-v2-problem" role="alert" data-testid="child-member-missing">{{ t("orphans.new.childMissing") }}</p>
      <label v-for="m in members" :key="m.id" class="flex min-h-11 cursor-pointer items-start gap-v2-12 rounded-v2-md border border-v2-border p-v2-12">
        <input type="radio" name="child" class="mt-1 size-4" :aria-labelledby="`${uid}-${m.id}`" :aria-describedby="`${uid}-${m.id}-facts`" :checked="draft.member?.id === m.id" @change="pick(m)" />
        <span>
          <span :id="`${uid}-${m.id}`" class="block font-v2-strong">{{ m.full_name }}</span>
          <span :id="`${uid}-${m.id}-facts`" class="block text-v2-caption text-v2-muted">{{ [m.date_of_birth ? fmt.date(m.date_of_birth) : "", m.age !== null ? t("orphans.new.age", { n: ageText(m.age, m.age_estimated) }) : ""].filter(Boolean).join(" · ") }}</span>
        </span>
      </label>
      <label class="flex min-h-11 cursor-pointer items-center gap-v2-12 rounded-v2-md border border-v2-border p-v2-12">
        <input type="radio" name="child" class="size-4" :aria-label="t('orphans.new.newChild')" :checked="draft.childMode === 'new'" data-testid="child-mode-new" @change="pick(null)" />
        <span class="font-v2-strong">{{ t("orphans.new.newChild") }}</span>
      </label>
    </fieldset>

    <div v-if="draft.childMode === 'new'" class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
      <UiFormField :label="t('orphans.fields.child_first_name')" required :error="nameMissing ? t('orphans.new.childNameMissing') : ''">
        <UiInput v-model="draft.child.first_name" maxlength="150" autocomplete="off" data-testid="child-first-name" />
      </UiFormField>
      <UiFormField :label="t('orphans.fields.child_last_name')">
        <UiInput v-model="draft.child.last_name" maxlength="150" autocomplete="off" />
      </UiFormField>
      <UiFormField :label="t('orphans.fields.child_gender')">
        <UiSelect v-model="draft.child.gender" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.genders', GENDERS)" />
      </UiFormField>
      <UiFormField :label="t('orphans.fields.child_date_of_birth')">
        <UiInput v-model="draft.child.date_of_birth" type="date" data-testid="child-birth" />
      </UiFormField>
      <label class="flex min-h-10 items-center gap-v2-8 text-v2-body-sm sm:col-span-2">
        <input v-model="draft.birthEstimated" type="checkbox" class="size-4" :aria-label="t('orphans.fields.birth_date_estimated')" /> {{ t("orphans.fields.birth_date_estimated") }}
      </label>
    </div>

    <OrphanDuplicateList v-if="props.candidates.length && !draft.duplicatesConfirmed" :candidates="props.candidates" @use-person="usePerson" @confirm="emit('confirm')" />
  </div>
</template>
