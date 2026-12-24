<script setup lang="ts">
import { computed, ref } from "vue";
import { Footprints, MoreHorizontal, Send, Trash2 } from "lucide-vue-next";
import type { OrphanDecision, ProposalKind } from "~/types/orphanWorkflow";
import type { OrphanDetail } from "~/types/orphans";
import { useOrphanDecisions } from "~/composables/useOrphanDecisions";
import { fileHeaderActions, type WorkflowAction } from "~/utils/orphanWorkflow";
import UiDropdown from "~/components/ui/Dropdown.vue";
import UiDropdownItem from "~/components/ui/DropdownItem.vue";
import OrphanProposalModal from "~/components/orphans/OrphanProposalModal.vue";

// The file header's actions: one primary — the file's next step (submit for a decision, else a home visit) — and one
// "⋯" with the proposals, "mother remarried" and delete, so a phone keeps a single row. Nothing here changes a status
// by itself: a decision opens for someone else (four eyes). Deleting is the page's (it is tied to the organization the
// file was read in), this only asks for it.
const props = defineProps<{ orphan: OrphanDetail; canDelete?: boolean }>();
const emit = defineEmits<{ changed: []; remove: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const router = useRouter();
const charity = useCharity();
const decisions = useOrphanDecisions();
const preparing = ref<"submit" | ProposalKind | null>(null);

const header = computed(() => fileHeaderActions(props.orphan));
const hasMenu = computed(() => header.value.menu.length > 0 || props.canDelete);

function primary() {
  if (header.value.primary === "submit") return void (preparing.value = "submit");
  void router.push(`/orphans/visits/collect?orphan=${props.orphan.id}`);
}

async function run(action: WorkflowAction) {
  if (action !== "mother_remarried") return void (preparing.value = action);
  // Only in the charity it was asked in: a switch while the confirm is open ends it.
  const askedIn = charity.current.value?.id;
  const asked = await dialog.confirm({ message: t("orphans.workflow.motherConfirm"), confirmText: t("orphans.workflow.actions.mother_remarried"), subject: props.orphan.file_number });
  if (!asked || charity.current.value?.id !== askedIn) return;
  try {
    await decisions.motherRemarried(props.orphan.id);
    toast.success(t("orphans.workflow.motherDone"));
    emit("changed");
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

function done(_decision: OrphanDecision) {
  preparing.value = null;
  emit("changed");
}
</script>

<template>
  <div v-if="header.primary || hasMenu" class="flex flex-nowrap items-center gap-v2-8" data-testid="orphan-workflow">
    <UiButton v-if="header.primary" :data-testid="`workflow-${header.primary}`" @click="primary">
      <component :is="header.primary === 'submit' ? Send : Footprints" class="size-4" aria-hidden="true" />
      {{ t(header.primary === "submit" ? "orphans.workflow.actions.submit" : "orphans.visits.add") }}
    </UiButton>
    <UiDropdown v-if="hasMenu">
      <template #trigger="{ toggle, attrs }">
        <UiIconButton variant="outline" :label="t('orphans.workflow.more')" v-bind="attrs" data-testid="workflow-more" @click="toggle">
          <MoreHorizontal class="size-5" aria-hidden="true" />
        </UiIconButton>
      </template>
      <UiDropdownItem v-for="action in header.menu" :key="action" :data-testid="`workflow-${action}`" @select="run(action)">{{ t(`orphans.workflow.actions.${action}`) }}</UiDropdownItem>
      <UiDropdownItem v-if="canDelete" :icon="Trash2" danger data-testid="orphan-delete" @select="emit('remove')">{{ t("common.delete") }}</UiDropdownItem>
    </UiDropdown>
    <OrphanProposalModal :orphan="orphan" :action="preparing" @done="done" @close="preparing = null" />
  </div>
</template>
