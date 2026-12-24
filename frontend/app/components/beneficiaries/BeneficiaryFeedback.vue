<script setup lang="ts">
import { MessageSquare, Plus, ShieldAlert, Trash2 } from "lucide-vue-next";
import type { Beneficiary, BeneficiaryFeedbackItem, FeedbackCounts, Membership } from "~/types";
import { isClient } from "~/utils/env";

const props = defineProps<{ charityId: string; beneficiaryId?: string | null; canEdit: boolean }>();

const { t } = useI18n();
const fmt = useFormat();
const dialog = useConfirm();
const api = useApi();
const toast = useToast();

const base = computed(() => `/charities/${props.charityId}`);
const TYPES = ["complaint", "suggestion", "appreciation", "question", "request"];
const CHANNELS = ["in_person", "phone", "form", "email", "other"];
const STATUSES = ["new", "in_review", "resolved", "closed"];

const items = ref<BeneficiaryFeedbackItem[]>([]);
const counts = ref<FeedbackCounts>({ total: 0, open: 0, resolved: 0, avg_satisfaction: null, by_type: {} });
const beneficiaries = ref<Beneficiary[]>([]);
const members = ref<Membership[]>([]);
const loading = ref(true);
const refreshing = ref(false);
const loadFailed = ref(false);
const typeFilter = ref("");
const statusFilter = ref("");

const hasFilters = computed(() => !!typeFilter.value || !!statusFilter.value);

const typeOptions = computed(() => TYPES.map((ty) => ({ value: ty, label: t(`beneficiaries.fb_${ty}`) })));
const channelOptions = computed(() => CHANNELS.map((ch) => ({ value: ch, label: t(`beneficiaries.ch_${ch}`) })));
const statusOptions = computed(() => STATUSES.map((s) => ({ value: s, label: t(`beneficiaries.fs_${s}`) })));
const beneficiaryOptions = computed(() => beneficiaries.value.map((b) => ({ value: b.id, label: b.full_name })));
const memberOptions = computed(() => members.value.map((m) => ({ value: m.id, label: m.user_name })));
const satisfactionOptions = [1, 2, 3, 4, 5].map((n) => ({ value: String(n), label: String(n) }));

/** The shareable public form. */
const publicFormUrl = computed(() => (!isClient || props.beneficiaryId ? "" : `${window.location.origin}/feedback/${props.charityId}`));

async function refresh() {
  refreshing.value = !loading.value;
  try {
    const p = new URLSearchParams();
    if (props.beneficiaryId) p.set("beneficiary_id", props.beneficiaryId);
    if (typeFilter.value) p.set("type", typeFilter.value);
    if (statusFilter.value) p.set("status", statusFilter.value);
    const [list, c] = await Promise.all([
      api.get<{ count: number; results: BeneficiaryFeedbackItem[] }>(`${base.value}/feedback?${p}`),
      // Counts endpoint has no beneficiary filter — the tiles are hidden in that mode.
      props.beneficiaryId
        ? Promise.resolve(counts.value)
        : api.get<FeedbackCounts>(`${base.value}/feedback-counts`),
    ]);
    items.value = list.results;
    counts.value = c;
    loadFailed.value = false;
  } catch (e) {
    loadFailed.value = true;
    toast.error(api.resolveError(e));
  } finally {
    loading.value = false;
    refreshing.value = false;
  }
}
watch([() => props.beneficiaryId, typeFilter, statusFilter], refresh, { immediate: true });
onMounted(async () => {
  [beneficiaries.value, members.value] = await Promise.all([
    // The recipient picker is locked when scoped to a single beneficiary.
    props.beneficiaryId
      ? Promise.resolve([])
      : api
          .get<{ results: Beneficiary[] }>(`${base.value}/beneficiaries?limit=200`)
          .then((r) => r.results)
          .catch(() => []),
    api.get<Membership[]>(`${base.value}/members`).catch(() => []),
  ]);
});

function clearFilters() {
  typeFilter.value = "";
  statusFilter.value = "";
}

function typeClass(ty: string) {
  return { complaint: "bg-rose-100 text-rose-800", suggestion: "bg-blue-100 text-blue-800", appreciation: "bg-emerald-100 text-emerald-800", question: "bg-amber-100 text-amber-800", request: "bg-violet-100 text-violet-800" }[ty] || "bg-slate-100 text-slate-700";
}
function statusClass(s: string) {
  return { new: "bg-blue-100 text-blue-800", in_review: "bg-amber-100 text-amber-800", resolved: "bg-emerald-100 text-emerald-800", closed: "bg-slate-100 text-slate-600" }[s] || "bg-slate-100 text-slate-700";
}
// Without the feedback/sensitive permission the server blanks who complained, and the
// content of items marked sensitive; say "hidden" rather than "anonymous"/"no message".
function recipientHidden(f: BeneficiaryFeedbackItem) {
  return !!f.sensitive_hidden && !f.beneficiary_name && !f.household_code;
}
function contentHidden(f: BeneficiaryFeedbackItem) {
  return !!f.sensitive_hidden && f.is_sensitive;
}
// The server refuses any change to a complaint this person may not read (a new status would overwrite what is hidden).
const canChange = (f: BeneficiaryFeedbackItem) => props.canEdit && !contentHidden(f);
function recipientName(f: BeneficiaryFeedbackItem) {
  if (recipientHidden(f)) return t("common.hidden");
  return f.beneficiary_name || f.contact_name || f.household_code || t("beneficiaries.anonymous");
}

// ── Add ──
const showAdd = ref(false);
const adding = ref(false);
const addForm = reactive({ type: "complaint", channel: "in_person", beneficiary_id: "", message: "", satisfaction: "", contact_name: "", is_sensitive: false });
function openAdd() {
  Object.assign(addForm, { type: "complaint", channel: "in_person", beneficiary_id: props.beneficiaryId || "", message: "", satisfaction: "", contact_name: "", is_sensitive: false });
  showAdd.value = true;
}
async function submitAdd() {
  if (!addForm.message.trim() || adding.value) return;
  adding.value = true;
  try {
    await api.post(`${base.value}/feedback`, {
      type: addForm.type, channel: addForm.channel, beneficiary_id: addForm.beneficiary_id || null,
      message: addForm.message.trim(),
      satisfaction: addForm.satisfaction ? Number(addForm.satisfaction) : null,
      contact_name: addForm.contact_name, is_sensitive: addForm.is_sensitive,
    });
    showAdd.value = false;
    toast.success(t("beneficiaries.feedbackSaved"));
    await refresh();
  } catch (e) {
    toast.error(api.resolveError(e));
  } finally {
    adding.value = false;
  }
}

// ── Detail / resolve ──
const detail = ref<BeneficiaryFeedbackItem | null>(null);
const savingDetail = ref(false);
const resolveForm = reactive({ status: "new", assigned_to_id: "", resolution: "" });
function openDetail(f: BeneficiaryFeedbackItem) {
  detail.value = f;
  Object.assign(resolveForm, { status: f.status, assigned_to_id: f.assigned_to_id || "", resolution: f.resolution || "" });
}
async function saveDetail() {
  if (!detail.value || savingDetail.value) return;
  savingDetail.value = true;
  try {
    await api.patch(`${base.value}/feedback/${detail.value.id}`, {
      status: resolveForm.status, assigned_to_id: resolveForm.assigned_to_id || null, resolution: resolveForm.resolution,
    });
    detail.value = null;
    toast.success(t("beneficiaries.feedbackSaved"));
    await refresh();
  } catch (e) {
    toast.error(api.resolveError(e));
  } finally {
    savingDetail.value = false;
  }
}
async function remove(f: BeneficiaryFeedbackItem) {
  if (!(await dialog.confirm({ message: t("beneficiaries.deleteFeedbackConfirm"), danger: true, confirmText: t("common.delete") }))) return;
  try {
    await api.delete(`${base.value}/feedback/${f.id}`);
    await refresh();
  } catch (e) {
    toast.error(api.resolveError(e));
  }
}
</script>

<template>
  <div>
    <PublicLinkCard
      v-if="publicFormUrl"
      class="mb-3"
      :url="publicFormUrl"
      :title="t('beneficiaries.publicFeedbackLink')"
      :description="t('beneficiaries.publicFeedbackLinkHint')"
      download-name="feedback-form-qr"
    />
    <div class="mb-3 flex flex-wrap items-center justify-between gap-3">
      <dl v-if="!beneficiaryId" class="flex flex-wrap gap-3">
        <div class="rounded-xl bg-rose-50 px-4 py-2"><dt class="text-xs text-rose-800">{{ t("beneficiaries.fbOpen") }}</dt><dd class="text-2xl font-bold tabular-nums text-rose-700">{{ fmt.number(counts.open) }}</dd></div>
        <div class="rounded-xl bg-emerald-50 px-4 py-2"><dt class="text-xs text-emerald-800">{{ t("beneficiaries.fbResolved") }}</dt><dd class="text-2xl font-bold tabular-nums text-emerald-700">{{ fmt.number(counts.resolved) }}</dd></div>
        <div class="rounded-xl bg-amber-50 px-4 py-2"><dt class="text-xs text-amber-800">{{ t("beneficiaries.fbAvgSat") }}</dt><dd class="text-2xl font-bold tabular-nums text-amber-700">{{ counts.avg_satisfaction === null ? "—" : fmt.number(counts.avg_satisfaction, 0, 1) }}</dd></div>
      </dl>
      <div class="flex flex-wrap items-center gap-2">
        <label class="w-40">
          <span class="sr-only">{{ t("beneficiaries.fbType") }}</span>
          <UiSelect v-model="typeFilter" :options="typeOptions" :placeholder="t('beneficiaries.allTypes')" size="sm" />
        </label>
        <label class="w-40">
          <span class="sr-only">{{ t("beneficiaries.fbStatus") }}</span>
          <UiSelect v-model="statusFilter" :options="statusOptions" :placeholder="t('beneficiaries.allFbStatuses')" size="sm" />
        </label>
        <UiButton v-if="canEdit" size="sm" @click="openAdd"><Plus class="size-3.5" /> {{ t("beneficiaries.addFeedback") }}</UiButton>
      </div>
    </div>

    <UiSkeletonList v-if="loading" variant="table" :rows="4" />

    <UiErrorState v-else-if="loadFailed && !items.length" compact @retry="refresh" />

    <EmptyState
      v-else-if="!items.length && hasFilters"
      variant="filtered"
      :title="t('common.noMatches')"
      :description="t('common.noMatchesHint')"
      @clear="clearFilters"
    />

    <EmptyState v-else-if="!items.length" :title="t('beneficiaries.noFeedback')" :icon="MessageSquare" />

    <UiCard v-else :class="`overflow-x-auto transition-opacity duration-150 ${refreshing ? 'opacity-60' : ''}`">
      <table class="w-full text-sm" :aria-busy="refreshing">
        <thead class="bg-slate-50 text-xs uppercase tracking-wider text-slate-600">
          <tr>
            <th scope="col" class="px-3 py-2 text-left">{{ t("beneficiaries.fbType") }}</th>
            <th scope="col" class="px-3 py-2 text-left">{{ t("beneficiaries.message") }}</th>
            <th scope="col" class="px-3 py-2 text-left">{{ t("beneficiaries.recipient") }}</th>
            <th scope="col" class="px-3 py-2 text-center">{{ t("beneficiaries.satisfaction") }}</th>
            <th scope="col" class="px-3 py-2 text-left">{{ t("beneficiaries.fbStatus") }}</th>
            <th v-if="canEdit" scope="col" class="w-12"><span class="sr-only">{{ t("common.actions") }}</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="f in items" :key="f.id" class="border-t border-slate-100 hover:bg-slate-50/50">
            <td class="px-3 py-2">
              <span class="flex flex-wrap items-center gap-1">
                <span :class="['rounded px-2 py-0.5 text-xs', typeClass(f.type)]">{{ t(`beneficiaries.fb_${f.type}`) }}</span>
                <span v-if="f.is_sensitive" class="inline-flex items-center gap-0.5 rounded bg-rose-50 px-1.5 py-0.5 text-[11px] font-medium text-rose-800">
                  <ShieldAlert class="size-3" aria-hidden="true" /> {{ t("beneficiaries.sensitiveBadge") }}
                </span>
              </span>
            </td>
            <td class="max-w-xs px-3 py-2">
              <button
                type="button"
                class="block w-full truncate rounded text-left text-slate-700 hover:text-primary-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                :aria-label="t('beneficiaries.openFeedback', { name: recipientName(f) })"
                data-testid="feedback-open"
                @click="openDetail(f)"
              >
                <UiHiddenValue v-if="contentHidden(f)" />
                <template v-else>{{ f.message || t("beneficiaries.noMessage") }}</template>
              </button>
              <span class="text-[11px] text-muted-foreground">{{ fmt.date(f.created_at) }}</span>
            </td>
            <td class="px-3 py-2">
              <UiHiddenValue v-if="recipientHidden(f)" />
              <template v-else>{{ recipientName(f) }}</template>
            </td>
            <td class="px-3 py-2 text-center tabular-nums">{{ f.satisfaction ?? "—" }}</td>
            <td class="px-3 py-2"><span :class="['rounded px-2 py-0.5 text-xs', statusClass(f.status)]">{{ t(`beneficiaries.fs_${f.status}`) }}</span></td>
            <td v-if="canEdit" class="px-2 py-1 text-right">
              <UiIconButton v-if="canChange(f)" size="sm" variant="danger" :label="t('beneficiaries.deleteFeedback')" @click="remove(f)">
                <Trash2 class="size-4" />
              </UiIconButton>
            </td>
          </tr>
        </tbody>
      </table>
    </UiCard>

    <!-- Add modal -->
    <UiModal :open="showAdd" :title="t('beneficiaries.addFeedback')" @close="showAdd = false">
      <form class="space-y-3" @submit.prevent="submitAdd">
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <UiFormField :label="t('beneficiaries.fbType')"><UiSelect v-model="addForm.type" :options="typeOptions" /></UiFormField>
          <UiFormField :label="t('beneficiaries.channel')"><UiSelect v-model="addForm.channel" :options="channelOptions" /></UiFormField>
          <UiFormField v-if="!beneficiaryId" :label="t('beneficiaries.recipient')">
            <UiSelect v-model="addForm.beneficiary_id" :options="beneficiaryOptions" :placeholder="t('beneficiaries.anonymous')" />
          </UiFormField>
          <UiFormField :label="t('beneficiaries.satisfaction')"><UiSelect v-model="addForm.satisfaction" :options="satisfactionOptions" placeholder="—" /></UiFormField>
        </div>
        <UiFormField v-if="!addForm.beneficiary_id" :label="t('beneficiaries.contactName')"><UiInput v-model="addForm.contact_name" /></UiFormField>
        <UiFormField :label="t('beneficiaries.message')" required><UiTextarea v-model="addForm.message" :rows="3" /></UiFormField>
        <label class="flex items-center gap-2 text-sm"><input v-model="addForm.is_sensitive" type="checkbox" /> {{ t("beneficiaries.sensitive") }}</label>
        <div class="mt-5 flex justify-end gap-2 border-t pt-4">
          <UiButton variant="outline" type="button" @click="showAdd = false">{{ t("common.cancel") }}</UiButton>
          <UiButton type="submit" :disabled="!addForm.message.trim()" :loading="adding">{{ t("common.save") }}</UiButton>
        </div>
      </form>
    </UiModal>

    <!-- Detail / resolve modal -->
    <UiModal :open="!!detail" :title="t('beneficiaries.feedbackDetail')" @close="detail = null">
      <div v-if="detail" class="space-y-3">
        <div class="flex flex-wrap items-center gap-2">
          <span :class="['rounded px-2 py-0.5 text-xs', typeClass(detail.type)]">{{ t(`beneficiaries.fb_${detail.type}`) }}</span>
          <span v-if="detail.is_sensitive" class="inline-flex items-center gap-0.5 rounded bg-rose-50 px-1.5 py-0.5 text-[11px] font-medium text-rose-800">
            <ShieldAlert class="size-3" aria-hidden="true" /> {{ t("beneficiaries.sensitiveBadge") }}
          </span>
          <span class="text-xs text-muted-foreground">{{ t(`beneficiaries.ch_${detail.channel}`) }} · {{ recipientName(detail) }} · {{ fmt.dateTime(detail.created_at) }}</span>
        </div>
        <p class="whitespace-pre-line rounded-lg bg-slate-50 p-3 text-sm"><UiHiddenValue v-if="contentHidden(detail)" /><template v-else>{{ detail.message || "—" }}</template></p>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <UiFormField :label="t('beneficiaries.fbStatus')"><UiSelect v-model="resolveForm.status" :options="statusOptions" :disabled="!canChange(detail)" /></UiFormField>
          <UiFormField :label="t('beneficiaries.assignee')"><UiSelect v-model="resolveForm.assigned_to_id" :options="memberOptions" placeholder="—" :disabled="!canChange(detail)" /></UiFormField>
        </div>
        <UiFormField :label="t('beneficiaries.resolution')"><UiTextarea v-model="resolveForm.resolution" :disabled="!canChange(detail)" :rows="3" /></UiFormField>
      </div>
      <div class="mt-5 flex justify-end gap-2 border-t pt-4">
        <UiButton variant="outline" @click="detail = null">{{ t("common.close") }}</UiButton>
        <UiButton v-if="detail && canChange(detail)" :loading="savingDetail" @click="saveDetail">{{ t("common.save") }}</UiButton>
      </div>
    </UiModal>
  </div>
</template>
