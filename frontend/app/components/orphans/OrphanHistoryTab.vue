<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { AccessLogRow, ChangeField, OrphanHistory } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";
import { careDiff, changeFieldKey, changeValueText } from "~/utils/orphans";

// History: the file's own books — changes (identity, health, documents and images only as "changed", never their
// values), care changes with their reason, status changes — and who opened protected parts of this file.
const props = defineProps<{ orphanId: string }>();

const { t, te } = useI18n();
const fmt = useFormat();
const api = useApi();
const charity = useCharity();
const orphans = useOrphans();
const books = ref<OrphanHistory | null>(null);
const access = ref<AccessLogRow[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");

async function load() {
  state.value = "loading";
  try {
    const [history, log] = await Promise.all([orphans.history(props.orphanId), orphans.accessLog({ orphanId: props.orphanId, limit: 50 }).catch(() => [])]);
    books.value = history;
    access.value = log;
    state.value = "ready";
  } catch (err) {
    error.value = api.resolveError(err);
    state.value = "error";
  }
}
watch(() => props.orphanId, load, { immediate: true });

const who = (by: { name: string } | null, at: string) => [by?.name ?? t("orphans.history.system"), fmt.dateTime(at)].join(" · ");
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;
/** A book value in words; a day as a date, a person field (user ids) by the name the server sent beside it. */
function valueText(f: ChangeField, side: "before" | "after"): string {
  const value = f[side];
  const name = side === "before" ? f.before_name : f.after_name;
  if (name) return name;
  if (name === null && value) return t("orphans.history.unknownPerson");
  if (typeof value === "string" && ISO_DAY.test(value)) return fmt.date(value);
  return changeValueText(f.field, value, t);
}
function fieldLine(f: ChangeField): string {
  // A custom field's entry carries its label (the server's, current).
  const name = f.label || (f.field.startsWith("custom.") || f.field.startsWith("household_custom.") ? f.field.split(".")[1] ?? f.field : t(changeFieldKey(f.field)));
  if (f.hidden) return `${name}: ${t("orphans.history.hiddenValue")}`;
  if (f.before === undefined) return `${name}: ${valueText(f, "after")}`;
  return `${name}: ${valueText(f, "before")} → ${valueText(f, "after")}`;
}
// The server answers every row of this file's access log only to settings and identity holders; anyone else gets
// the rows of their own opens, so an empty list for them is "not yours to see", never "nobody opened it".
const seesWholeLog = computed(() => charity.hasPermission("orphans.settings") || charity.hasPermission("orphans.identity"));
/** The access row's detail in words: a document's type, the health view (wellbeing, visits); an export's reason as typed. */
function accessDetail(row: AccessLogRow): string {
  const key = row.action === "document" ? `orphans.docTypes.${row.detail}` : row.action === "health" ? `orphans.history.accessDetails.${row.detail}` : "";
  return key && te(key) ? t(key) : row.detail;
}
const careLine = (before: Record<string, unknown>, after: Record<string, unknown>) =>
  careDiff(before, after).map((key) => `${t(`orphans.fields.${key}`)}: ${changeValueText(key, before[key], t)} → ${changeValueText(key, after[key], t)}`);
const statusWord = (value: string) => (value ? t(`orphans.statuses.${value}`) : "—");
</script>

<template>
  <div class="space-y-v2-24" data-testid="orphan-history-tab">
    <UiSkeletonList v-if="state === 'loading'" :rows="4" variant="list" />
    <UiErrorState v-else-if="state === 'error'" :message="error" @retry="load" />
    <template v-else-if="books">
      <UiSection :title="t('orphans.history.status')" flush>
        <p v-if="!books.status.length" class="text-v2-body-sm text-v2-muted">{{ t("orphans.history.none") }}</p>
        <ol v-else class="space-y-v2-8" data-testid="history-status">
          <li v-for="(row, i) in books.status" :key="i" class="text-v2-body-sm">
            <span class="font-v2-strong">{{ statusWord(row.from_status) }} → {{ statusWord(row.to_status) }}</span>
            <template v-if="row.reason"> · {{ t(`orphans.reasons.${row.reason}`) }}</template>
            <template v-if="row.note"> · {{ row.note }}</template>
            <span class="block text-v2-caption text-v2-muted">{{ who(row.by, row.at) }}</span>
          </li>
        </ol>
      </UiSection>
      <UiSection :title="t('orphans.history.care')">
        <p v-if="!books.care.length" class="text-v2-body-sm text-v2-muted">{{ t("orphans.history.none") }}</p>
        <ol v-else class="space-y-v2-8" data-testid="history-care">
          <li v-for="(row, i) in books.care" :key="i" class="text-v2-body-sm">
            <span v-for="line in careLine(row.before, row.after)" :key="line" class="block">{{ line }}</span>
            <span v-if="row.reason" class="block">{{ t("orphans.history.reason") }}: {{ row.reason }}</span>
            <span class="block text-v2-caption text-v2-muted">{{ who(row.by, row.at) }}</span>
          </li>
        </ol>
      </UiSection>
      <UiSection :title="t('orphans.history.changes')">
        <p v-if="!books.changes.length" class="text-v2-body-sm text-v2-muted">{{ t("orphans.history.none") }}</p>
        <ol v-else class="space-y-v2-8" data-testid="history-changes">
          <li v-for="(row, i) in books.changes" :key="i" class="text-v2-body-sm">
            <span class="font-v2-strong">{{ t(`orphans.history.actions.${row.action}`) }}<template v-if="row.source === 'import'"> ({{ t("orphans.history.fromImport") }})</template></span>
            <span v-for="f in row.fields" :key="f.field" class="block">{{ fieldLine(f) }}</span>
            <span class="block text-v2-caption text-v2-muted">{{ who(row.by, row.at) }}</span>
          </li>
        </ol>
      </UiSection>
      <UiSection :title="t('orphans.history.access')" :description="t(seesWholeLog ? 'orphans.history.accessIntro' : 'orphans.history.accessOwnIntro')">
        <p v-if="!access.length" class="text-v2-body-sm text-v2-muted" data-testid="history-access-empty">{{ t(seesWholeLog ? "orphans.history.none" : "orphans.history.accessNotYours") }}</p>
        <ol v-else class="space-y-v2-4" data-testid="history-access">
          <li v-for="row in access" :key="row.id" class="text-v2-body-sm">
            {{ t(`orphans.history.accessActions.${row.action}`) }}<template v-if="row.detail"> · {{ accessDetail(row) }}</template>
            <span class="block text-v2-caption text-v2-muted">{{ who(row.user, row.at) }}</span>
          </li>
        </ol>
      </UiSection>
    </template>
  </div>
</template>
