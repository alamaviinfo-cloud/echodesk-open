<script setup lang="ts">
import { computed } from "vue";
import type { OrphanFileInput } from "~/types/orphans";
import { EVIDENCE, LOSS_CAUSES, PARENT_STATUSES, VERIFICATIONS, choiceOptions, parentDetailsShown } from "~/utils/orphans";

// One parent's block: status, and once the parent is not alive (or not known to be) the date, cause, evidence and
// how far it is verified. The computed class follows the two statuses.
const props = defineProps<{ parent: "father" | "mother" }>();
const form = defineModel<OrphanFileInput>("form", { required: true });

const { t } = useI18n();
const key = <S extends string>(suffix: S) => `${props.parent}_${suffix}` as `${"father" | "mother"}_${S}`;
const status = computed(() => form.value[key("status")] ?? "unknown");
const detailed = computed(() => parentDetailsShown(status.value));
const value = (suffix: "status_date" | "cause" | "evidence" | "verification") => (form.value[key(suffix)] ?? "") as string;
function set(suffix: "status" | "status_date" | "cause" | "evidence" | "verification", next: string) {
  (form.value as Record<string, unknown>)[key(suffix)] = suffix === "status_date" ? next || null : next;
}
</script>

<template>
  <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2" :data-testid="`orphan-parent-${parent}`">
    <UiFormField :label="t(`orphans.fields.${parent}_name`)" class="sm:col-span-2">
      <UiInput :model-value="String(form[key('name')] ?? '')" maxlength="200" :data-testid="`${parent}-name`" @update:model-value="(form as Record<string, unknown>)[key('name')] = $event" />
    </UiFormField>
    <UiFormField :label="t(`orphans.fields.${parent}_status`)" required class="sm:col-span-2">
      <UiSelect :model-value="status" :options="choiceOptions(t, 'orphans.parentStatus', PARENT_STATUSES)" :data-testid="`${parent}-status`" @update:model-value="set('status', $event)" />
    </UiFormField>
    <template v-if="detailed">
      <UiFormField :label="t(`orphans.fields.${parent}_status_date`)" :hint="t('orphans.care.dateHint')">
        <UiInput type="date" :model-value="value('status_date')" @update:model-value="set('status_date', $event)" />
      </UiFormField>
      <UiFormField :label="t(`orphans.fields.${parent}_cause`)">
        <UiSelect :model-value="value('cause')" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.causes', LOSS_CAUSES)" @update:model-value="set('cause', $event)" />
      </UiFormField>
      <UiFormField :label="t(`orphans.fields.${parent}_evidence`)">
        <UiSelect :model-value="value('evidence')" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.evidence', EVIDENCE)" :data-testid="`${parent}-evidence`" @update:model-value="set('evidence', $event)" />
      </UiFormField>
      <UiFormField :label="t(`orphans.fields.${parent}_verification`)">
        <UiSelect :model-value="value('verification') || 'unverified'" :options="choiceOptions(t, 'orphans.verification', VERIFICATIONS)" @update:model-value="set('verification', $event)" />
      </UiFormField>
    </template>
  </div>
</template>
