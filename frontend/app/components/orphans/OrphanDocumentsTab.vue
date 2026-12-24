<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from "vue";
import { ExternalLink, FileLock2, Pencil } from "lucide-vue-next";
import type { OrphanDocument, OrphanDocumentType } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";
import { useOrphanStepUp } from "~/composables/useOrphanStepUp";
import { problemFamily } from "~/utils/orphans";
import OrphanDocumentModal from "~/components/orphans/OrphanDocumentModal.vue";
import OrphanStepUpModal from "~/components/orphans/OrphanStepUpModal.vue";

// Documents: the nine document types with what the file needs (required follows the file: a death certificate once
// a parent died, a guardianship document under a court guardian …). Files open only for `orphans.identity` after the
// step-up, through a short-lived personal link kept in this tab's memory.
const props = defineProps<{ orphanId: string; canEdit: boolean; canOpen: boolean }>();
const emit = defineEmits<{ changed: [] }>();

const { t } = useI18n();
const fmt = useFormat();
const api = useApi();
const toast = useToast();
const orphans = useOrphans();
const stepUp = useOrphanStepUp();
const docs = ref<OrphanDocument[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const editing = ref<OrphanDocument | null>(null);
const links = ref<Partial<Record<OrphanDocumentType, string>>>({});
const opening = ref<OrphanDocumentType | null>(null);

async function load() {
  state.value = docs.value.length ? "ready" : "loading";
  try {
    docs.value = await orphans.documents(props.orphanId);
    state.value = "ready";
  } catch (err) {
    error.value = api.resolveError(err);
    state.value = "error";
  }
}
watch(() => props.orphanId, () => { links.value = {}; void load(); }, { immediate: true });
onBeforeUnmount(() => (links.value = {}));

function updated(next: OrphanDocument[]) {
  docs.value = next;
  links.value = {};
  emit("changed");
}

async function open(doc: OrphanDocument) {
  opening.value = doc.doc_type;
  try {
    const link = await stepUp.run(() => orphans.openDocument(props.orphanId, doc.doc_type));
    if (link) links.value = { ...links.value, [doc.doc_type]: link.url };
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    opening.value = null;
  }
}

const detail = (d: OrphanDocument) => [
  d.present ? t("orphans.documents.present") : t("orphans.documents.absent"),
  d.issued_on ? t("orphans.documents.issued", { date: fmt.date(d.issued_on) }) : "",
  d.valid_until ? t("orphans.documents.validUntil", { date: fmt.date(d.valid_until) }) : "",
  d.verified_by ? t("orphans.documents.verifiedBy", { name: d.verified_by.name }) : "",
].filter(Boolean).join(" · ");
</script>

<template>
  <UiSection :title="t('orphans.documents.title')" :description="t('orphans.documents.intro')" flush data-testid="orphan-documents-tab">
    <UiSkeletonList v-if="state === 'loading'" :rows="5" variant="list" />
    <UiErrorState v-else-if="state === 'error'" compact :message="error" @retry="load" />
    <ul v-else class="divide-y divide-v2-border rounded-v2-md border border-v2-border">
      <li v-for="d in docs" :key="d.doc_type" class="flex flex-wrap items-center justify-between gap-v2-8 p-v2-12" :data-testid="`doc-${d.doc_type}`">
        <div class="min-w-0 space-y-v2-4">
          <p class="flex flex-wrap items-center gap-v2-8 font-v2-strong text-v2-strong">
            {{ t(`orphans.docTypes.${d.doc_type}`) }}
            <span v-if="d.required" class="text-v2-caption font-normal text-v2-muted">{{ t("orphans.documents.required") }}</span>
            <UiStatusBadge v-if="d.problem" :family="problemFamily(d.problem)" :label="t(`orphans.docProblems.${d.problem}`)" />
            <UiStatusBadge v-else-if="d.verified" family="done" :label="t('orphans.documents.verified')" />
          </p>
          <p class="text-v2-caption text-v2-muted">{{ detail(d) }}<template v-if="d.note"> · {{ d.note }}</template></p>
        </div>
        <div class="flex flex-wrap items-center gap-v2-8">
          <a v-if="links[d.doc_type]" :href="links[d.doc_type]" target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-v2-4 text-v2-body-sm font-v2-strong text-v2-brand-text hover:underline" data-testid="doc-link">
            <ExternalLink class="size-4" aria-hidden="true" /> {{ t("orphans.documents.openLink") }}
          </a>
          <UiButton v-else-if="d.has_file && canOpen" size="sm" variant="outline" :loading="opening === d.doc_type" data-testid="doc-open" @click="open(d)">
            <FileLock2 class="size-4" aria-hidden="true" /> {{ t("orphans.documents.openFile") }}
          </UiButton>
          <span v-else-if="d.has_file" class="text-v2-caption text-v2-muted">{{ t("orphans.documents.fileKept") }}</span>
          <UiIconButton v-if="canEdit" size="sm" variant="ghost" :label="t('orphans.documents.edit', { type: t(`orphans.docTypes.${d.doc_type}`) })" data-testid="doc-edit" @click="editing = d">
            <Pencil class="size-4" aria-hidden="true" />
          </UiIconButton>
        </div>
      </li>
    </ul>
    <OrphanDocumentModal :orphan-id="orphanId" :document="editing" @saved="updated" @close="editing = null" />
    <OrphanStepUpModal :open="stepUp.open.value" @verified="stepUp.verified" @close="stepUp.cancel" />
  </UiSection>
</template>
