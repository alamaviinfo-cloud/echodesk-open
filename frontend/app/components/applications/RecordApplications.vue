<script setup lang="ts">
import { onMounted, ref } from "vue";
import { ClipboardList } from "lucide-vue-next";
import type { ApplicationKind, ApplicationPage, ApplicationRow } from "~/types/applications";
import ApplicationStatusBadge from "~/components/applications/ApplicationStatusBadge.vue";
import { useApplicationAccess } from "~/composables/useApplicationAccess";

// On a volunteer / beneficiary page: the applications this person sent through public forms
// (their custom answers and documents open from here). Renders nothing when there are none.
const props = defineProps<{ charityId: string; kind: ApplicationKind; recordId: string }>();

const { t } = useI18n();
const api = useApi();
const fmt = useFormat();
const access = useApplicationAccess();
const rows = ref<ApplicationRow[]>([]);

onMounted(async () => {
  if (!access.can(props.kind, "view")) return;
  const param = props.kind === "volunteer" ? "volunteer_id" : "beneficiary_id";
  try {
    const page = await api.get<ApplicationPage>(`/charities/${props.charityId}/applications?kind=${props.kind}&${param}=${props.recordId}&limit=20`);
    rows.value = page.results;
  } catch {
    /* optional section */
  }
});
</script>

<template>
  <UiCard v-if="rows.length" class="space-y-2 p-4" data-testid="record-applications">
    <h2 class="flex items-center gap-2 text-sm font-semibold text-foreground">
      <ClipboardList class="size-4 text-primary-600" aria-hidden="true" /> {{ t("applications.record.title") }}
    </h2>
    <ul class="divide-y divide-border">
      <li v-for="row in rows" :key="row.id" class="flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-sm">
        <NuxtLink :to="`/forms/applications/${row.id}`" class="min-w-0 flex-1 truncate font-medium text-primary-700 underline-offset-2 hover:underline">
          {{ row.form_title }}
        </NuxtLink>
        <span class="font-mono text-xs text-slate-500">{{ row.reference_code }}</span>
        <span class="text-xs text-slate-500">{{ fmt.date(row.created_at) }}</span>
        <ApplicationStatusBadge :status="row.status" />
      </li>
    </ul>
  </UiCard>
</template>
