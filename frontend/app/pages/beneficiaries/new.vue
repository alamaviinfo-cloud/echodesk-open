<script setup lang="ts">
import BeneficiaryCreatePage from "~/components/beneficiaries/BeneficiaryCreatePage.vue";
import HouseholdCreatePage from "~/components/beneficiaries/HouseholdCreatePage.vue";

// A new beneficiary as a full page: `?kind=household` is a new household, otherwise one
// person. Editing stays in its modal.
definePageMeta({ middleware: "auth" });

const route = useRoute();
const household = computed(() => route.query.kind === "household");
</script>

<template>
  <HouseholdCreatePage v-if="household" key="household" />
  <BeneficiaryCreatePage v-else key="individual" />
</template>
