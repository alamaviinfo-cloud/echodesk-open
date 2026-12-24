<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Plus } from "lucide-vue-next";
import type { ProtectionConcern } from "~/types/orphanWorkflow";
import type { OrphanDetail } from "~/types/orphans";
import { useOrphanProtection } from "~/composables/useOrphanProtection";
import OrphanConcernList from "~/components/orphans/OrphanConcernList.vue";

// Koruma (the file's tab): exists only for `orphans.protection` holders — the page never renders it, never counts it
// and never asks the server for anything about it for anyone else. Lists the track filtered to this child.
const props = defineProps<{ orphan: OrphanDetail }>();

const { t } = useI18n();
const api = useApi();
const protection = useOrphanProtection();
const all = ref<ProtectionConcern[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const adding = ref(false);
const file = computed(() => ({ id: props.orphan.id, household_id: props.orphan.household_id, file_number: props.orphan.file_number, full_name: props.orphan.full_name }));
const mine = computed(() => all.value.filter((c) => c.orphan?.id === props.orphan.id));

async function load() {
  if (!protection.allowed()) return;
  try {
    all.value = await protection.list();
    state.value = "ready";
  } catch (err) {
    error.value = api.resolveError(err);
    state.value = "error";
  }
}
watch(() => props.orphan.id, load, { immediate: true });

function changed(concern: ProtectionConcern) {
  all.value = all.value.some((c) => c.id === concern.id) ? all.value.map((c) => (c.id === concern.id ? concern : c)) : [concern, ...all.value];
}
</script>

<template>
  <UiSection v-if="protection.allowed()" :title="t('orphans.protection.title')" :description="t('orphans.protection.sealedNote')" data-testid="orphan-protection-tab">
    <template #action>
      <UiButton size="sm" data-testid="concern-new" @click="adding = true"><Plus class="size-4" aria-hidden="true" /> {{ t("orphans.protection.new") }}</UiButton>
    </template>
    <UiSkeletonList v-if="state === 'loading'" :rows="2" />
    <UiErrorState v-else-if="state === 'error'" compact :message="error || t('orphans.protection.loadFailed')" @retry="load" />
    <OrphanConcernList v-else v-model:adding="adding" :concerns="mine" :file="file" :empty-title="t('orphans.protection.tabEmpty')" @changed="changed" />
  </UiSection>
</template>
