<script setup lang="ts">
import { Send, Trash2 } from "lucide-vue-next";
import type { BeneficiaryNote } from "~/types";

const props = defineProps<{ charityId: string; beneficiaryId: string }>();

const { t } = useI18n();
const fmt = useFormat();

const dialog = useConfirm();
const api = useApi();
const toast = useToast();
const charity = useCharity();

const notes = ref<BeneficiaryNote[]>([]);
const loading = ref(true);
const draft = ref("");
const saving = ref(false);

const base = computed(() => `/charities/${props.charityId}/beneficiaries/${props.beneficiaryId}`);
const canAdd = computed(() => charity.hasAnyPermission("beneficiaries.edit", "beneficiaries.create"));
// The backend only lets the author delete a note; hide the button for everyone else.
const currentUserId = computed(() => charity.permissions.value?.user_id ?? null);

async function load() {
  loading.value = true;
  try {
    const list = await api.get<BeneficiaryNote[]>(`${base.value}/notes`);
    notes.value = [...list].sort((a, b) => b.created_at.localeCompare(a.created_at));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    loading.value = false;
  }
}
watch(() => props.beneficiaryId, load, { immediate: true });

async function addNote() {
  const note = draft.value.trim();
  if (!note) return;
  saving.value = true;
  try {
    await api.post<BeneficiaryNote>(`${base.value}/notes`, { note });
    draft.value = "";
    toast.success(t("beneficiaries.noteAdded"));
    await load();
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}

function canDelete(note: BeneficiaryNote): boolean {
  return !!note.created_by_id && note.created_by_id === currentUserId.value;
}

async function removeNote(note: BeneficiaryNote) {
  if (!(await dialog.confirm({ message: t("beneficiaries.deleteConfirm"), danger: true, confirmText: t("common.delete") }))) return;
  try {
    await api.delete(`${base.value}/notes/${note.id}`);
    toast.success(t("beneficiaries.noteDeleted"));
    await load();
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

function formatDateTime(value: string): string {
  return fmt.dateTime(value);
}

function initials(name: string): string {
  return name.split(" ").map((p) => p[0]).join("").slice(0, 2).toLocaleUpperCase() || "?";
}
</script>

<template>
  <div>
    <UiSkeletonList v-if="loading" :rows="2" />

    <template v-else>
      <p v-if="!notes.length" class="text-v2-body-sm text-v2-muted">
        {{ t("beneficiaries.noNotes") }}
      </p>

      <ol v-else class="relative ms-3 space-y-v2-16 border-s border-v2-border">
        <li v-for="note in notes" :key="note.id" class="ms-4" data-testid="note-item">
          <span class="absolute -start-3 grid size-6 place-items-center rounded-full bg-v2-brand-soft text-[11px] font-v2-strong text-v2-brand-text ring-2 ring-v2-surface">
            {{ initials(note.created_by_name) }}
          </span>
          <div class="flex items-start gap-2">
            <div class="min-w-0 flex-1">
              <p class="text-v2-body-sm text-v2-muted">
                <span class="font-medium text-v2-strong">{{ note.created_by_name || "—" }}</span>
                · {{ formatDateTime(note.created_at) }}
              </p>
              <p class="whitespace-pre-line text-v2-body text-v2-text">{{ note.note }}</p>
            </div>
            <UiIconButton
              v-if="canDelete(note)"
              size="sm"
              variant="danger"
              :label="t('common.delete')"
              data-testid="note-delete"
              @click="removeNote(note)"
            >
              <Trash2 class="size-4" />
            </UiIconButton>
          </div>
        </li>
      </ol>

      <!-- items-end: the button sits on the textarea's bottom edge, like a message composer. -->
      <div v-if="canAdd" class="mt-4 flex items-end gap-2">
        <UiTextarea v-model="draft" :rows="2" :placeholder="t('beneficiaries.notePlaceholder')" :aria-label="t('beneficiaries.notePlaceholder')" class="text-sm" />
        <UiButton size="sm" class="shrink-0" :loading="saving" :disabled="!draft.trim()" data-testid="note-submit" @click="addNote">
          <Send class="size-3.5" /> {{ t("beneficiaries.addNote") }}
        </UiButton>
      </div>
    </template>
  </div>
</template>
