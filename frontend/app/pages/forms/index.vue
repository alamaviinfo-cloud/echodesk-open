<script setup lang="ts">
import { onMounted } from "vue";
import ApplicationsPage from "~/components/people/ApplicationsPage.vue";
import { useApplicationAccess } from "~/composables/useApplicationAccess";
import FormNewChooser from "~/components/forms/FormNewChooser.vue";

// Applications: one inbox, and a tab with the forms people apply through.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const charity = useCharity();
const access = useApplicationAccess();
usePageTitle(computed(() => t("people.applications.title")));

const charityId = computed(() => charity.current.value?.id ?? "");

onMounted(() => {
  if (!access.viewKinds.value.length) return navigateTo({ path: "/no-access", query: { from: "/forms" } });
});

const choosing = ref(false);

function createForm() {
  choosing.value = true;
}
</script>

<template>
  <div v-if="charityId">
    <ApplicationsPage :charity-id="charityId" @create-form="createForm" />
    <FormNewChooser :open="choosing" @close="choosing = false" />
  </div>
</template>
