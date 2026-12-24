<script setup lang="ts">
import { ref, watch } from "vue";
import { FileClock, PackageCheck, Send } from "lucide-vue-next";
import type { ApplicationDetail } from "~/types/applications";

/**
 * "Eksik belge": staff ask the applicant of an open volunteer application for documents — the text goes to
 * the applicant by e-mail at once, as written (the optional reminder follows) — and say "Documents geldi" when they
 * arrive. Changing it needs `volunteers.edit` (`canEdit`); others only read the request.
 */
const props = defineProps<{ application: ApplicationDetail; url: string; canEdit: boolean }>();
const emit = defineEmits<{ updated: [detail: ApplicationDetail] }>();

const MAX = 2000;
const { t } = useI18n();
const api = useApi();
const toast = useToast();
const fmt = useFormat();
const text = ref("");
const busy = ref<"send" | "clear" | null>(null);
const open = computed(() => props.application.status === "new" || props.application.status === "duplicate");
const current = computed(() => props.application.missing_documents ?? "");

watch(() => props.application.id, () => (text.value = ""), { immediate: true });

async function save(value: string, action: "send" | "clear") {
  busy.value = action;
  try {
    const detail = await api.put<ApplicationDetail>(props.url, { text: value });
    toast.success(t(action === "send" ? "applications.documents.sent" : "applications.documents.cleared"));
    text.value = "";
    emit("updated", detail);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = null;
  }
}
</script>

<template>
  <section v-if="open || current" class="space-y-v2-8 rounded-v2-md border border-v2-border bg-v2-surface p-v2-16 text-v2-body-sm" data-testid="missing-documents">
    <h2 class="flex items-center gap-v2-8 font-v2-strong"><FileClock class="size-4" aria-hidden="true" /> {{ t("applications.documents.title") }}</h2>
    <div v-if="current" class="space-y-v2-4" data-testid="missing-documents-current">
      <p class="whitespace-pre-line break-words text-v2-text">{{ current }}</p>
      <p v-if="application.missing_documents_at" class="text-v2-caption text-v2-muted">{{ t("applications.documents.askedAt", { date: fmt.dateTime(application.missing_documents_at) }) }}</p>
      <UiButton v-if="canEdit && open" size="sm" variant="outline" :loading="busy === 'clear'" data-testid="missing-documents-clear" @click="save('', 'clear')">
        <PackageCheck class="size-4" aria-hidden="true" /> {{ t("applications.documents.arrived") }}
      </UiButton>
    </div>
    <p v-else class="text-v2-muted">{{ t("applications.documents.hint") }}</p>
    <template v-if="canEdit && open">
      <UiFormField :label="t(current ? 'applications.documents.newRequest' : 'applications.documents.request')" :hint="t('applications.documents.requestHint')">
        <UiTextarea v-model="text" :rows="3" :maxlength="MAX" data-testid="missing-documents-text" />
      </UiFormField>
      <UiButton size="sm" :disabled="!text.trim()" :loading="busy === 'send'" data-testid="missing-documents-send" @click="save(text.trim(), 'send')">
        <Send class="size-4 rtl:-scale-x-100" aria-hidden="true" /> {{ t("applications.documents.send") }}
      </UiButton>
    </template>
  </section>
</template>
