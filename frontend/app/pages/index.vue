<script setup lang="ts">
import { shallowRef } from "vue";
import ShellBootSkeleton from "~/components/layout/ShellBootSkeleton.vue";

/** Root page: goes to the sign-in page, or to the home page when signed in. */
definePageMeta({ layout: false });

const auth = useAuth();

// While the redirect waits, the shell's first paint instead of a blank white page. Only after mount: the server renders
// the empty page.
const boot = shallowRef(false);

onMounted(() => {
  boot.value = true;
  void navigateTo(auth.isAuthenticated.value ? "/today" : "/auth/login");
});
</script>

<template>
  <ShellBootSkeleton v-if="boot" />
  <div v-else />
</template>
