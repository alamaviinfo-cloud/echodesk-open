<script setup lang="ts">
import { computed } from "vue";
import { AlertTriangle, UserRound } from "lucide-vue-next";
import type { BeneficiaryLookupItem } from "~/types/quick";
import { recentAidDays } from "~/utils/quickAid";

/** The person the aid goes to, kept in view on the later steps, with a way to pick someone else. */
const props = defineProps<{ person: BeneficiaryLookupItem }>();
const emit = defineEmits<{ change: [] }>();
const { t } = useI18n();
const fmt = useFormat();

const subtitle = computed(() => [props.person.code, props.person.household_code].filter(Boolean).join(" · "));
const recentAid = computed(() => recentAidDays(props.person.last_aid_at) !== null);
</script>

<template>
  <div class="rounded-2xl border border-border bg-card p-3" data-testid="quick-chosen-person">
    <div class="flex items-center gap-3">
      <span class="grid size-11 shrink-0 place-items-center rounded-full bg-primary-50 text-primary-600" aria-hidden="true">
        <UserRound class="size-5" />
      </span>
      <div class="min-w-0 flex-1">
        <p class="truncate text-base font-semibold">{{ person.full_name }}</p>
        <p class="truncate text-sm text-slate-600">{{ subtitle }}</p>
      </div>
      <UiButton variant="ghost" size="sm" class="shrink-0 text-primary-700" data-testid="quick-change-person" @click="emit('change')">
        {{ t("quick.distribution.changePerson") }}
      </UiButton>
    </div>
    <p
      v-if="recentAid"
      class="mt-2 flex items-start gap-2 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900"
      role="note"
      data-testid="quick-recent-aid"
    >
      <AlertTriangle class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      {{ t("quick.distribution.recentAidWarning", {
        date: fmt.date(person.last_aid_at),
        type: person.last_aid_type ? t(`beneficiaries.aid_${person.last_aid_type}`) : "",
      }) }}
    </p>
  </div>
</template>
