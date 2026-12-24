<script setup lang="ts">
import { MoreHorizontal, PenLine, Printer, Trash2 } from "lucide-vue-next";

/**
 * A distribution row's actions behind one "⋯" (the narrow table of the beneficiary panel): take or replace the
 * signature (`canSign`), print the signed sheet, delete (`canEdit`). The list does the work; this only asks.
 */
defineProps<{ label: string; canSign: boolean; canEdit: boolean }>();
const emit = defineEmits<{ sign: []; print: []; remove: [] }>();
const { t } = useI18n();
</script>

<template>
  <UiDropdown width-class="w-52" teleport>
    <template #trigger="{ toggle, attrs }">
      <UiIconButton v-bind="attrs" size="sm" :label="t('beneficiaries.distributionActions', { name: label })" data-testid="distribution-row-menu" @click="toggle">
        <MoreHorizontal class="size-4" />
      </UiIconButton>
    </template>
    <UiDropdownItem v-if="canSign" :icon="PenLine" data-testid="distribution-sign" @select="emit('sign')">{{ t("beneficiaries.captureSignature") }}</UiDropdownItem>
    <UiDropdownItem :icon="Printer" data-testid="distribution-print" @select="emit('print')">{{ t("beneficiaries.printSheet") }}</UiDropdownItem>
    <UiDropdownItem v-if="canEdit" :icon="Trash2" danger data-testid="distribution-delete" @select="emit('remove')">{{ t("beneficiaries.deleteDistribution") }}</UiDropdownItem>
  </UiDropdown>
</template>
