<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import type { ConcernType, ProtectionConcern, RiskLevel } from "~/types/orphanWorkflow";
import type { OrphanRow } from "~/types/orphans";
import { useOrphanProtection } from "~/composables/useOrphanProtection";
import { useOrphans } from "~/composables/useOrphans";
import { choiceOptions } from "~/utils/orphans";
import { CONCERN_TYPES, RISK_LEVELS, TEXT_MAX } from "~/utils/orphanProtection";

export interface ConcernFile {
  id: string;
  household_id: string;
  file_number: string;
  full_name: string;
}

// A protection record (`orphans.protection` only): a new one for a file (fixed from the file's tab, searched on the
// officers' page) or an edit. Recorded without the family's consent (child-protection practice).
const props = defineProps<{ open: boolean; concern: ProtectionConcern | null; file?: ConcernFile | null }>();
const emit = defineEmits<{ saved: [concern: ProtectionConcern]; close: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const protection = useOrphanProtection();
const orphans = useOrphans();
const picked = ref<ConcernFile | null>(null);
const query = ref("");
const found = ref<ConcernFile[]>([]);
const type = ref<ConcernType | "">("");
const risk = ref<RiskLevel | "">("");
const observed = ref("");
const actions = ref("");
const nextFollowUp = ref("");
const tried = ref(false);
const busy = ref(false);

watch(() => [props.open, props.concern?.id], () => {
  const c = props.concern;
  picked.value = props.file ?? null;
  query.value = "";
  found.value = [];
  type.value = c?.concern_type ?? "";
  risk.value = c?.risk_level ?? "";
  observed.value = c?.observed ?? "";
  actions.value = c?.actions_taken ?? "";
  nextFollowUp.value = c?.next_follow_up_on ?? "";
  tried.value = false;
});

const errors = computed(() => ({
  file: !props.concern && !picked.value ? t("orphans.protection.errors.fileRequired") : undefined,
  type: !type.value ? t("orphans.protection.errors.typeRequired") : undefined,
  risk: !risk.value ? t("orphans.protection.errors.riskRequired") : undefined,
}));

let timer: ReturnType<typeof setTimeout> | null = null;
let seq = 0;

async function search() {
  if (timer) clearTimeout(timer);
  const id = ++seq;
  const q = query.value.trim();
  if (!q) return void (found.value = []);
  try {
    const page = await orphans.list({ q, page_size: 10 });
    if (id !== seq) return;
    found.value = page.items.map(fileOf);
  } catch (err) {
    if (id === seq) toast.error(api.resolveError(err));
  }
}
// Searches as one types, like the other search boxes; Enter still searches at once.
watch(query, () => {
  if (timer) clearTimeout(timer);
  timer = setTimeout(search, 300);
});
onBeforeUnmount(() => timer && clearTimeout(timer));
const fileOf = (row: OrphanRow): ConcernFile => ({ id: row.id, household_id: row.household_id, file_number: row.file_number, full_name: row.full_name });

async function save() {
  if (busy.value) return;
  tried.value = true;
  if (errors.value.file || errors.value.type || errors.value.risk || !type.value || !risk.value) return;
  busy.value = true;
  const fields = { concern_type: type.value, risk_level: risk.value, observed: observed.value.trim(), actions_taken: actions.value.trim(), next_follow_up_on: nextFollowUp.value || null };
  try {
    const answer = props.concern
      ? await protection.update(props.concern.id, fields)
      : await protection.create({ household_id: picked.value!.household_id, orphan_id: picked.value!.id, ...fields });
    toast.success(t("orphans.protection.saved"));
    emit("saved", answer);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" size="md" :title="t(concern ? 'orphans.protection.editTitle' : 'orphans.protection.newTitle')" @close="emit('close')">
    <form class="space-y-v2-12" data-testid="concern-form" @submit.prevent="save">
      <p class="text-v2-body-sm text-v2-muted">{{ t("orphans.protection.sealedNote") }}</p>
      <UiFormField v-if="!concern" :label="t('orphans.protection.fields.file')" :error="tried ? errors.file : undefined" required>
        <p v-if="picked" class="flex items-center justify-between gap-v2-8 rounded-v2-md border border-v2-border px-v2-12 py-v2-8" data-testid="concern-file">
          <span><span class="font-mono">{{ picked.file_number }}</span> · {{ picked.full_name }}</span>
          <UiButton v-if="!file" size="sm" variant="ghost" @click="picked = null">{{ t("common.edit") }}</UiButton>
        </p>
        <div v-else class="space-y-v2-8">
          <UiInput v-model="query" type="search" :placeholder="t('orphans.protection.fields.fileSearch')" data-testid="concern-file-search" @keydown.enter.prevent="search" />
          <ul v-if="found.length" class="divide-y divide-v2-border rounded-v2-md border border-v2-border">
            <li v-for="row in found" :key="row.id">
              <button type="button" class="w-full px-v2-12 py-v2-8 text-start hover:bg-v2-subtle" @click="picked = row"><span class="font-mono">{{ row.file_number }}</span> · {{ row.full_name }}</button>
            </li>
          </ul>
        </div>
      </UiFormField>
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('orphans.protection.fields.type')" :error="tried ? errors.type : undefined" required>
          <UiSelect :model-value="type" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.protection.types', CONCERN_TYPES)" data-testid="concern-type" @update:model-value="type = $event as ConcernType" />
        </UiFormField>
        <UiFormField :label="t('orphans.protection.fields.risk')" :error="tried ? errors.risk : undefined" required>
          <UiSelect :model-value="risk" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.protection.risks', RISK_LEVELS)" data-testid="concern-risk" @update:model-value="risk = $event as RiskLevel" />
        </UiFormField>
      </div>
      <UiFormField :label="t('orphans.protection.fields.observed')">
        <UiTextarea v-model="observed" :rows="3" :maxlength="TEXT_MAX" data-testid="concern-observed" />
      </UiFormField>
      <UiFormField :label="t('orphans.protection.fields.actions')">
        <UiTextarea v-model="actions" :rows="3" :maxlength="TEXT_MAX" />
      </UiFormField>
      <UiFormField :label="t('orphans.protection.fields.nextFollowUp')">
        <UiInput v-model="nextFollowUp" type="date" />
      </UiFormField>
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton :loading="busy" data-testid="concern-save" @click="save">{{ t("common.save") }}</UiButton>
    </template>
  </UiModal>
</template>
