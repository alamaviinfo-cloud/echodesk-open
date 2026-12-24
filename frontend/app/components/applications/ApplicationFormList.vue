<script setup lang="ts">
import { ref, watch } from "vue";
import { ClipboardList } from "lucide-vue-next";
import type { ApplicationForm, ApplicationKind } from "~/types/applications";
import ApplicationFormCard from "~/components/applications/ApplicationFormCard.vue";
import ApplicationShareModal from "~/components/applications/ApplicationShareModal.vue";
import { usePageRefresh } from "~/composables/usePageRefresh";

// The charity's application forms (per kind filter), each with share and edit.
const props = defineProps<{ charityId: string; kind: ApplicationKind | ""; editableKinds: ApplicationKind[]; showKind?: boolean }>();
const emit = defineEmits<{ create: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const forms = ref<ApplicationForm[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const sharing = ref<ApplicationForm | null>(null);

async function load(quiet = false) {
  if (!quiet) state.value = "loading";
  try {
    const query = props.kind ? `?kind=${props.kind}` : "";
    forms.value = await api.get<ApplicationForm[]>(`/charities/${props.charityId}/application-forms${query}`);
    state.value = "ready";
  } catch (err) {
    if (quiet && state.value === "ready") return toast.error(api.resolveError(err));
    error.value = api.resolveError(err);
    state.value = "error";
  }
}

function replaced(form: ApplicationForm) {
  forms.value = forms.value.map((f) => (f.id === form.id ? form : f));
  sharing.value = form;
}

watch(() => props.kind, () => load(), { immediate: true });
usePageRefresh(() => load(true));
</script>

<template>
  <section data-testid="application-form-list">
    <UiSkeletonList v-if="state === 'loading'" variant="cards" :rows="3" />
    <UiErrorState v-else-if="state === 'error'" :message="error" @retry="load()" />
    <EmptyState v-else-if="!forms.length" :icon="ClipboardList" :title="t('applications.forms.empty')" :description="t('applications.forms.emptyHint')">
      <template v-if="editableKinds.length" #actions>
        <UiButton data-testid="forms-empty-create" @click="emit('create')">{{ t("applications.forms.create") }}</UiButton>
      </template>
    </EmptyState>
    <div v-else class="grid grid-cols-[repeat(auto-fill,minmax(min(18rem,100%),1fr))] items-start gap-3">
      <ApplicationFormCard
        v-for="form in forms"
        :key="form.id"
        :form="form"
        :can-edit="editableKinds.includes(form.kind)"
        :show-kind="showKind"
        @share="sharing = $event"
      />
    </div>
    <ApplicationShareModal
      :form="sharing"
      :charity-id="charityId"
      :can-edit="!!sharing && editableKinds.includes(sharing.kind)"
      @close="sharing = null"
      @updated="replaced"
    />
  </section>
</template>
