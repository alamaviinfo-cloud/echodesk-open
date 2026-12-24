<script setup lang="ts">
import { AlertTriangle } from "lucide-vue-next";
import type { DuplicateCandidate } from "~/types/orphans";

// The duplicate guard's candidates before a new file opens: the same ID number, the same household + birth date + a
// similar name, or (`recent_entry`) a file the same person opened minutes ago with that birth date and a similar name.
// The person decides: go to the existing file, open the file for that person, or a new file anyway.
defineProps<{ candidates: DuplicateCandidate[] }>();
const emit = defineEmits<{ "use-person": [candidate: DuplicateCandidate]; confirm: [] }>();

const { t } = useI18n();
const fmt = useFormat();
</script>

<template>
  <div class="space-y-v2-12 rounded-v2-md border border-v2-waiting-border bg-v2-waiting-surface p-v2-12" role="alert" data-testid="orphan-duplicates">
    <p class="flex items-start gap-v2-8 font-v2-strong text-v2-strong">
      <AlertTriangle class="mt-0.5 size-4 shrink-0 text-v2-waiting" aria-hidden="true" /> {{ t("orphans.duplicates.title") }}
    </p>
    <ul class="space-y-v2-8">
      <li v-for="c in candidates" :key="c.beneficiary_id" class="flex flex-wrap items-center justify-between gap-v2-8 rounded-v2-sm bg-v2-surface p-v2-8">
        <span class="min-w-0">
          <span class="block font-v2-strong">{{ c.full_name || t("orphans.duplicates.unnamed") }}</span>
          <span class="block text-v2-caption text-v2-muted">
            {{ [c.file_number, c.household_code, c.birth_date ? fmt.date(c.birth_date) : ""].filter(Boolean).join(" · ") }}
            · {{ c.by.map((reason) => t(`orphans.duplicates.by.${reason}`)).join(", ") }}
          </span>
        </span>
        <NuxtLink v-if="c.orphan_id" :to="`/orphans/${c.orphan_id}`" class="text-v2-body-sm font-v2-strong text-v2-brand-text underline-offset-4 hover:underline" data-testid="duplicate-open">
          {{ t("orphans.duplicates.openFile") }}
        </NuxtLink>
        <UiButton v-else size="sm" variant="outline" data-testid="duplicate-use" @click="emit('use-person', c)">{{ t("orphans.duplicates.usePerson") }}</UiButton>
      </li>
    </ul>
    <div class="flex justify-end">
      <UiButton size="sm" variant="outline" data-testid="duplicate-confirm" @click="emit('confirm')">{{ t("orphans.duplicates.createAnyway") }}</UiButton>
    </div>
  </div>
</template>
