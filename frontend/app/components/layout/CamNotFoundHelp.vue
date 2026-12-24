<script setup lang="ts">
import { Search } from "lucide-vue-next";
import { fold } from "~/utils/fold";
import { searchStatusPages, suggestStatusPages, type StatusPageLink } from "~/utils/statusPage";
import { useStatusPageLinks } from "~/composables/useStatusPageLinks";

/**
 * The 404 sheet's way on: the address that was not found, a search over the
 * pages the person may open, and "Were you looking for" (the list the address lies under, near-typos). Nothing but
 * the address before the organization is known: there are no pages to offer yet.
 */
const props = defineProps<{ go: (to: string) => void }>();
const { t } = useI18n();
const route = useRoute();
const pages = useStatusPageLinks();

const path = computed(() => route.path);
const query = ref("");
const results = computed(() => searchStatusPages(query.value, pages.value, fold));
const suggestions = computed(() => suggestStatusPages(path.value, pages.value));

function open(page: StatusPageLink) {
  props.go(page.to);
}

function submit() {
  const first = results.value[0];
  if (first) open(first);
}
</script>

<template>
  <div class="cam-notfound" data-testid="cam-notfound">
    <code class="cam-notfound-address" data-testid="cam-notfound-address">{{ path }}</code>
    <form v-if="pages.length" class="cam-notfound-search" role="search" @submit.prevent="submit">
      <label class="sr-only" for="cam-notfound-q">{{ t("ui.cam.status.notFound.search") }}</label>
      <Search class="size-4" aria-hidden="true" />
      <input
        id="cam-notfound-q"
        v-model="query"
        type="search"
        autocomplete="off"
        :placeholder="t('ui.cam.status.notFound.search')"
        data-testid="cam-notfound-search"
      >
    </form>
    <ul v-if="query.trim()" class="cam-notfound-list" data-testid="cam-notfound-results">
      <li v-for="page in results" :key="page.to">
        <button type="button" @click="open(page)"><span>{{ page.label }}</span><small>{{ page.to }}</small></button>
      </li>
      <li v-if="!results.length" class="cam-notfound-none">{{ t("ui.cam.status.notFound.noResults") }}</li>
    </ul>
    <div v-else-if="suggestions.length" class="cam-notfound-maybe" data-testid="cam-notfound-maybe">
      <p>{{ t("ui.cam.status.notFound.maybe") }}</p>
      <ul class="cam-notfound-list">
        <li v-for="page in suggestions" :key="page.to">
          <button type="button" :data-testid="`cam-notfound-suggest-${page.reason}`" @click="open(page)">
            <span>{{ page.label }}</span>
            <small>{{ t(`ui.cam.status.notFound.${page.reason}`) }}</small>
          </button>
        </li>
      </ul>
    </div>
  </div>
</template>
