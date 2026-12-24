<script setup lang="ts">
import { parseIsoDate } from "~/utils/date";
import { AlarmClock, Clock } from "lucide-vue-next";
import { daysUntilDue, DUE_CHIP_CLASSES, dueUrgency } from "~/utils/taskUi";

const props = defineProps<{
  dueDate: string | null;
  completed?: boolean;
}>();

const { t } = useI18n();
const format = useFormat();

const urgency = computed(() => dueUrgency(props.dueDate, props.completed ?? false));

// Relative wording is what makes the chip scannable ("Today", "3 days", "2 days late");
// beyond a week the exact date is more useful than a large day count.
const label = computed(() => {
  if (!props.dueDate || !urgency.value) return "";
  const days = daysUntilDue(props.dueDate);
  if (urgency.value === "overdue" && days >= -7) return t("tasks.due.overdueShort", { n: -days });
  if (urgency.value === "today") return t("tasks.due.today");
  if (urgency.value === "soon" && days === 1) return t("tasks.due.tomorrow");
  if (urgency.value === "soon" || urgency.value === "upcoming") return t("tasks.due.inDays", { n: days });
  return new Intl.DateTimeFormat(format.tag.value, { day: "numeric", month: "short" }).format(parseIsoDate(props.dueDate));
});

const fullDate = computed(() => {
  if (!props.dueDate) return "";
  return format.date(props.dueDate.slice(0, 10), "long");
});
</script>

<template>
  <span
    v-if="urgency"
    class="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-semibold shrink-0"
    :class="DUE_CHIP_CLASSES[urgency]"
    :title="fullDate"
  >
    <component :is="urgency === 'overdue' ? AlarmClock : Clock" class="size-3" aria-hidden="true" />
    <span class="sr-only">{{ t("tasks.dueDate") }}:</span>
    {{ label }}
  </span>
</template>
