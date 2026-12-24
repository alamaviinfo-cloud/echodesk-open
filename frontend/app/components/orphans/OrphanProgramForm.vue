<script setup lang="ts">
import { computed } from "vue";
import type { EditForm } from "~/utils/orphanEdit";
import { EXIT_ROUTES, choiceOptions } from "~/utils/orphans";
import OrphanWorkerSelect from "~/components/orphans/OrphanWorkerSelect.vue";

// The programme fields of a file. The status has its own window (`orphans.decide`); a file not accepted yet cannot
// join the waiting list here (the accept decision does that). Only `orphans.edit` hands a file to another worker.
const props = defineProps<{ notAccepted?: boolean; canAssign: boolean }>();
const form = defineModel<EditForm>("form", { required: true });

const { t } = useI18n();
const charity = useCharity();
const text = (key: string) => String(form.value[key] ?? "");
const set = (key: string, value: unknown) => (form.value[key] = value);
const assign = computed(() => props.canAssign && charity.hasPermission("orphans.edit"));
const worker = computed({
  get: () => (form.value.responsible_worker_id as string | null) ?? null,
  set: (id: string | null) => set("responsible_worker_id", id),
});
const waiting = computed({
  get: () => !!form.value.on_waiting_list,
  set: (on: boolean) => set("on_waiting_list", on),
});
</script>

<template>
  <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2" data-testid="orphan-program-form">
    <UiFormField :label="t('orphans.fields.intake_date')">
      <UiInput type="date" :model-value="text('intake_date')" @update:model-value="set('intake_date', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.responsible_worker')">
      <OrphanWorkerSelect v-model="worker" :disabled="!assign" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.next_visit_date')" :hint="t('orphans.form.nextVisitHint')">
      <UiInput type="date" :model-value="text('next_visit_date')" @update:model-value="set('next_visit_date', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.planned_exit_date')" :hint="t('orphans.form.plannedExitHint')">
      <UiInput type="date" :model-value="text('planned_exit_date')" @update:model-value="set('planned_exit_date', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.planned_exit_route')">
      <UiSelect :model-value="text('planned_exit_route')" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.exitRoutes', EXIT_ROUTES)" @update:model-value="set('planned_exit_route', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.legacy_code')">
      <UiInput :model-value="text('legacy_code')" maxlength="64" @update:model-value="set('legacy_code', $event)" />
    </UiFormField>
    <label class="flex min-h-10 items-start gap-v2-8 text-v2-body-sm sm:col-span-2">
      <input v-model="waiting" type="checkbox" class="mt-0.5 size-4" :disabled="notAccepted" data-testid="edit-waiting-list" />
      <span>{{ t("orphans.fields.on_waiting_list") }}<span v-if="notAccepted" class="block text-v2-caption text-v2-muted">{{ t("orphans.form.waitingAfterAccept") }}</span></span>
    </label>
  </div>
</template>
