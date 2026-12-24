<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ArrowRight, ClipboardList, Plus } from "lucide-vue-next";
import PageHeader from "~/components/PageHeader.vue";
import ApplicationFormList from "~/components/applications/ApplicationFormList.vue";
import ApplicationsInbox from "~/components/people/ApplicationsInbox.vue";
import UiButton from "~/components/ui/Button.vue";
import UiTabs from "~/components/ui/Tabs.vue";
import { useApplicationAccess } from "~/composables/useApplicationAccess";
import type { ApplicationForm } from "~/types/applications";

/**
 * Applications (`/forms`): one inbox for volunteer and aid applications, and a tab with the forms people apply through.
 */
const props = defineProps<{ charityId: string }>();
const emit = defineEmits<{ "create-form": [] }>();

const { t } = useI18n();
const api = useApi();
const access = useApplicationAccess();

// Reached from the volunteers list with ?kind=volunteer: the header leads back there.
const route = useRoute();
const fromVolunteers = computed(() => route.query.kind === "volunteer");

const tab = useRouteTab<"inbox" | "forms">("tab", "inbox", ["inbox", "forms"]);
const tabs = computed(() => [
  { key: "inbox", label: t("people.applications.tabs.inbox") },
  { key: "forms", label: t("people.applications.tabs.settings") },
]);
const canCreate = computed(() => access.editKinds.value.length > 0);
const hasForms = ref<boolean | null>(null);

async function loadForms() {
  hasForms.value = null;
  if (!props.charityId || !access.viewKinds.value.length) return;
  try {
    hasForms.value = (await api.get<ApplicationForm[]>(`/charities/${props.charityId}/application-forms`)).length > 0;
  } catch {
    hasForms.value = null; // the hint is optional; the inbox shows its own error
  }
}
watch(() => props.charityId, loadForms, { immediate: true });
</script>

<template>
  <div data-testid="applications-page">
    <PageHeader
      :title="t('people.applications.title')"
      :description="t('people.applications.subtitle')"
      :icon="ClipboardList"
      :back-to="fromVolunteers ? '/volunteers' : undefined"
      :back-label="fromVolunteers ? t('volunteers.title') : undefined"
    >
      <template v-if="canCreate" #actions>
        <UiButton data-testid="applications-create" @click="emit('create-form')"><Plus class="size-4" aria-hidden="true" /> {{ t("people.applications.createForm") }}</UiButton>
      </template>
    </PageHeader>

    <p class="mb-v2-16 flex flex-wrap items-center gap-v2-4 text-v2-body-sm text-v2-muted" data-testid="applications-flow">
      <ArrowRight class="size-4" aria-hidden="true" /> {{ t("people.applications.flow") }}
    </p>

    <UiTabs v-model="tab" :tabs="tabs" id-prefix="applications" class="mb-v2-16" />
    <div :id="`applications-panel-${tab}`" role="tabpanel">
      <ApplicationsInbox
        v-if="tab === 'inbox'"
        :charity-id="charityId"
        :kinds="access.viewKinds.value"
        :editable-kinds="access.editKinds.value"
        :has-forms="hasForms"
        @create-form="emit('create-form')"
      />
      <ApplicationFormList
        v-else
        :charity-id="charityId"
        kind=""
        :editable-kinds="access.editKinds.value"
        :show-kind="access.viewKinds.value.length > 1"
        @create="emit('create-form')"
      />
    </div>
  </div>
</template>
