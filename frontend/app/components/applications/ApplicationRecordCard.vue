<script setup lang="ts">
import { ExternalLink, UserRoundCheck, UserRoundPlus } from "lucide-vue-next";
import type { ApplicationDetail } from "~/types/applications";

// The record the application belongs to: the one it created, or the existing person it matched.
const props = defineProps<{ application: ApplicationDetail }>();
const { t } = useI18n();
const record = computed(() => props.application.record);
const link = computed(() => {
  const r = record.value;
  if (!r || !r.available) return "";
  return r.type === "volunteer" ? `/volunteers/${r.id}` : `/beneficiaries/${r.id}`;
});
const statusLabel = computed(() => {
  const r = record.value;
  if (!r) return "";
  return t(`applications.recordStatuses.${r.type}.${r.status}`);
});
</script>

<template>
  <section
    class="space-y-2 rounded-xl border p-4"
    :class="application.created_record ? 'border-border bg-card' : 'border-amber-200 bg-amber-50/60'"
    data-testid="application-record"
  >
    <h2 class="flex items-center gap-2 text-sm font-semibold text-foreground">
      <UserRoundPlus v-if="application.created_record" class="size-4 text-primary-600" aria-hidden="true" />
      <UserRoundCheck v-else class="size-4 text-amber-700" aria-hidden="true" />
      {{ application.created_record ? t("applications.detail.createdRecord") : t("applications.detail.matchedRecord") }}
    </h2>
    <p v-if="!application.created_record" class="text-sm text-amber-900">
      {{ t("applications.detail.matchedHint", { reason: t(`applications.duplicateReasons.${application.duplicate_reason || "email"}`) }) }}
    </p>
    <div v-if="record" class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
      <NuxtLink v-if="link" :to="link" class="inline-flex items-center gap-1 font-medium text-primary-700 underline-offset-2 hover:underline" data-testid="record-link">
        {{ record.name }} <span class="font-mono text-xs text-slate-500">{{ record.code }}</span> <ExternalLink class="size-3.5" aria-hidden="true" />
      </NuxtLink>
      <span v-else class="text-slate-600">{{ record.name }} · {{ t("applications.detail.recordGone") }}</span>
      <UiBadge>{{ statusLabel }}</UiBadge>
      <span v-if="record.household_id" class="text-xs text-slate-500">{{ t("applications.detail.household") }}</span>
    </div>
    <p v-else class="text-sm text-slate-600">{{ t("applications.detail.recordGone") }}</p>
  </section>
</template>
