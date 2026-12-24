<script setup lang="ts">
import { AlertTriangle } from "lucide-vue-next";
import type { Beneficiary } from "~/types";

/** "This person is already registered" under a new person's phone / ID number, with a way to open the record. */
defineProps<{ duplicate: Beneficiary }>();

const { t } = useI18n();
</script>

<template>
  <div
    role="status"
    class="mt-v2-12 flex flex-wrap items-center gap-2 rounded-v2-md border border-v2-waiting-border bg-v2-waiting-surface px-3 py-2.5 text-v2-body-sm text-v2-waiting"
    data-testid="beneficiary-duplicate"
  >
    <AlertTriangle class="size-4 shrink-0" aria-hidden="true" />
    <span class="min-w-[12rem] flex-1">{{ t("beneficiaries.duplicateFound", { name: duplicate.full_name, code: duplicate.code }) }}</span>
    <slot />
  </div>
</template>
