<script setup lang="ts">
import { ArrowRight, ClipboardList, Zap } from "lucide-vue-next";
import PeopleListPage from "~/components/people/PeopleListPage.vue";
import VolunteerPanel from "~/components/volunteers/cam/VolunteerPanel.vue";
import { useApplicationAccess } from "~/composables/useApplicationAccess";
import type { Volunteer } from "~/types";
import { camAnnounce } from "~/composables/useCamEcho";

definePageMeta({ middleware: "auth" });

// Volunteers: the one people list template (components/people). A new volunteer is the page `/volunteers/new`.
const { t } = useI18n();
const charity = useCharity();
const route = useRoute();
const router = useRouter();
usePageTitle(computed(() => t("volunteers.title")));
// Bumped after an import so the template's list loads again.
const listVersion = ref(0);

const showQuickAdd = ref(false);
const showImport = ref(false);

const charityId = computed(() => charity.current.value?.id);
const canCreate = computed(() => charity.hasPermission("volunteers.create"));
const canImport = computed(() => charity.hasPermission("volunteers.import"));
// The applications are a link above the list (not one more header button); Applications links back here.
const applicationAccess = useApplicationAccess();
const canSeeApplications = computed(() => applicationAccess.can("volunteer", "view"));

function onQuickAdded(volunteer: Volunteer) {
  showQuickAdd.value = false;
  camAnnounce(volunteer.id);
  void router.push(`/volunteers/${volunteer.id}`);
}
</script>

<template>
  <div>
    <PeopleListPage
      :key="listVersion"
      kind="volunteer"
      :charity-id="charityId"
      record-panel
      @add="router.push('/volunteers/new')"
      @import="showImport = true"
    >
      <template #above>
        <NuxtLink
          v-if="canSeeApplications"
          :to="{ path: '/forms', query: { kind: 'volunteer' } }"
          class="mb-v2-12 inline-flex items-center gap-v2-8 text-v2-body-sm font-v2-strong text-v2-brand hover:underline"
          data-testid="people-applications"
        >
          <ClipboardList class="size-4" aria-hidden="true" /> {{ t("applications.listLink.volunteer") }}
          <ArrowRight class="size-4 rtl:-scale-x-100" aria-hidden="true" />
        </NuxtLink>
      </template>
      <!-- A row opens the volunteer beside the list (`?item=`). -->
      <template #panel="{ panel, reload }">
        <VolunteerPanel :panel="panel" @changed="reload" />
      </template>
      <template #more>
        <UiButton v-if="canCreate" key="quick" variant="outline" data-testid="people-quick-add" @click="showQuickAdd = true">
          <Zap class="size-4" /> {{ t("volunteers.quickAdd") }}
        </UiButton>
      </template>
    </PeopleListPage>
    <VolunteerQuickAddModal
      v-if="charityId"
      :open="showQuickAdd"
      :charity-id="charityId"
      @close="showQuickAdd = false"
      @saved="onQuickAdded"
    />

    <VolunteerImportModal
      v-if="charityId && canImport"
      :open="showImport"
      :charity-id="charityId"
      @close="showImport = false"
      @imported="listVersion++"
    />
  </div>
</template>
