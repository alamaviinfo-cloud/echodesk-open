<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { ClipboardCheck } from "lucide-vue-next";
import type { OpenItem } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";
import { problemFamily } from "~/utils/orphans";

// "To complete": files with a missing, expired or expiring document or a missing consent (exited files left out).
const props = defineProps<{ charityId: string }>();

const { t } = useI18n();
const fmt = useFormat();
const api = useApi();
const orphans = useOrphans(() => props.charityId);
const items = ref<OpenItem[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const mineOnly = ref(false);
const current = useCurrentUser();
const me = current.user;
onMounted(() => void current.ensure());
const shown = computed(() => (mineOnly.value ? items.value.filter((i) => i.responsible_worker?.id === me.value?.id) : items.value));

async function load() {
  if (!props.charityId) return;
  if (!items.value.length) state.value = "loading";
  try {
    items.value = await orphans.openItems();
    state.value = "ready";
  } catch (err) {
    error.value = api.resolveError(err);
    state.value = "error";
  }
}
watch(() => props.charityId, load, { immediate: true });
</script>

<template>
  <div class="space-y-v2-12" data-testid="orphan-open-items">
    <label class="flex min-h-10 items-center gap-v2-8 text-v2-body-sm">
      <input v-model="mineOnly" type="checkbox" class="size-4" data-testid="open-items-mine" />
      {{ t("orphans.list.mine") }}
    </label>
    <UiSkeletonList v-if="state === 'loading'" :rows="4" variant="cards" />
    <UiErrorState v-else-if="state === 'error'" :message="error" @retry="load" />
    <EmptyState v-else-if="!shown.length" :icon="ClipboardCheck" :title="t('orphans.openItems.empty')" :description="t('orphans.openItems.emptyHint')" />
    <ul v-else class="divide-y divide-v2-border rounded-v2-md border border-v2-border bg-v2-surface">
      <li v-for="item in shown" :key="item.id" class="relative space-y-v2-8 p-v2-12">
        <div class="flex flex-wrap items-baseline justify-between gap-v2-8">
          <NuxtLink :to="{ path: `/orphans/${item.id}`, query: { tab: item.documents.length ? 'documents' : 'consents' } }" class="font-v2-strong text-v2-strong after:absolute after:inset-0">
            {{ item.full_name }}
          </NuxtLink>
          <span class="font-mono text-v2-caption text-v2-muted">{{ item.file_number }}</span>
        </div>
        <div class="flex flex-wrap gap-v2-4">
          <UiStatusBadge
            v-for="doc in item.documents"
            :key="doc.doc_type"
            :family="problemFamily(doc.problem)"
            :label="`${t(`orphans.docTypes.${doc.doc_type}`)}: ${t(`orphans.docProblems.${doc.problem}`)}${doc.valid_until ? ` (${fmt.date(doc.valid_until)})` : ''}`"
          />
          <UiStatusBadge
            v-for="purpose in item.consents"
            :key="purpose"
            family="waiting"
            :label="t('orphans.openItems.consentMissing', { purpose: t(`orphans.consentPurposes.${purpose}`) })"
          />
        </div>
        <p v-if="item.responsible_worker" class="text-v2-caption text-v2-muted">{{ t("orphans.fields.responsible_worker") }}: {{ item.responsible_worker.name }}</p>
      </li>
    </ul>
  </div>
</template>
