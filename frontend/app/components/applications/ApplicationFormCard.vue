<script setup lang="ts">
import { Pencil, Share2 } from "lucide-vue-next";
import type { ApplicationForm } from "~/types/applications";

// A form in the list: kind, on/off, how many applications wait, edit and share.
defineProps<{ form: ApplicationForm; canEdit: boolean; showKind?: boolean }>();
defineEmits<{ share: [form: ApplicationForm] }>();
const { t } = useI18n();
</script>

<template>
  <UiCard class="flex flex-col gap-3 p-4" data-testid="application-form-card">
    <div class="space-y-1">
      <NuxtLink :to="`/forms/${form.id}`" class="block text-base font-semibold text-foreground hover:underline">{{ form.title }}</NuxtLink>
      <div class="flex flex-wrap gap-1.5">
        <UiBadge v-if="showKind" variant="info">{{ t(`applications.kinds.${form.kind}`) }}</UiBadge>
        <UiBadge :variant="form.is_active ? 'success' : 'default'">{{ form.is_active ? t("applications.forms.active") : t("applications.forms.inactive") }}</UiBadge>
      </div>
    </div>
    <dl class="grid grid-cols-3 gap-2 text-center">
      <div class="rounded-lg bg-primary-50 px-2 py-1.5">
        <dt class="text-xs text-slate-600">{{ t("applications.statuses.new") }}</dt>
        <dd class="text-lg font-semibold tabular-nums text-primary-800">{{ form.counts.new }}</dd>
      </div>
      <div class="rounded-lg bg-amber-50 px-2 py-1.5">
        <dt class="text-xs text-slate-600">{{ t("applications.statuses.duplicate") }}</dt>
        <dd class="text-lg font-semibold tabular-nums text-amber-800">{{ form.counts.duplicate }}</dd>
      </div>
      <div class="rounded-lg bg-slate-50 px-2 py-1.5">
        <dt class="text-xs text-slate-600">{{ t("applications.forms.total") }}</dt>
        <dd class="text-lg font-semibold tabular-nums text-slate-800">{{ form.counts.total }}</dd>
      </div>
    </dl>
    <p class="text-xs text-slate-500">
      {{ t("applications.forms.questionCount", { n: form.fields.length }, form.fields.length) }}
      <template v-if="form.team_name"> · {{ form.team_name }}</template>
    </p>
    <div class="mt-auto flex gap-2">
      <UiButton size="sm" variant="outline" class="flex-1" data-testid="form-share" @click="$emit('share', form)">
        <Share2 class="size-4" aria-hidden="true" /> {{ t("applications.forms.share") }}
      </UiButton>
      <NuxtLink
        v-if="canEdit"
        :to="`/forms/${form.id}`"
        class="inline-flex h-9 flex-1 items-center justify-center gap-2 rounded-lg border border-input bg-background px-3 text-sm font-medium shadow-sm hover:bg-muted [@media(pointer:coarse)]:h-11"
      >
        <Pencil class="size-4" aria-hidden="true" /> {{ t("common.edit") }}
      </NuxtLink>
    </div>
  </UiCard>
</template>
