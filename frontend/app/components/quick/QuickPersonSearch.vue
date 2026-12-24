<script setup lang="ts">
import { computed, onMounted } from "vue";
import { Search, UserPlus, Users } from "lucide-vue-next";
import type { BeneficiaryLookupItem } from "~/types/quick";
import { useBeneficiaryLookup } from "~/composables/useBeneficiaryLookup";

/** Step 1 of the distribution flow: find the person by name, code or phone — or register a new one. */
const query = defineModel<string>("query", { default: "" });
const emit = defineEmits<{ select: [person: BeneficiaryLookupItem]; create: [] }>();

const { t } = useI18n();
const charity = useCharity();
const lookup = useBeneficiaryLookup(query);
const canCreate = computed(() => charity.hasPermission("beneficiaries.create"));
const seesPhones = computed(() => charity.hasPermission("beneficiaries.view_sensitive"));
const capped = computed(() => lookup.count.value > lookup.results.value.length);

onMounted(() => void lookup.search());
defineExpose({ refresh: lookup.search });
</script>

<template>
  <div class="space-y-3">
    <label class="relative block">
      <span class="sr-only">{{ t("quick.person.searchLabel") }}</span>
      <Search class="pointer-events-none absolute left-3.5 top-1/2 size-5 -translate-y-1/2 text-slate-400" aria-hidden="true" />
      <input
        v-model="query"
        type="search"
        inputmode="search"
        enterkeyhint="search"
        autocomplete="off"
        autocorrect="off"
        spellcheck="false"
        class="h-12 w-full rounded-xl border border-input bg-background pl-11 pr-3 text-base shadow-sm placeholder:text-slate-400 focus-visible:border-primary-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-200"
        :placeholder="seesPhones ? t('quick.person.searchPlaceholderPhone') : t('quick.person.searchPlaceholder')"
        data-testid="quick-person-search"
      >
    </label>

    <UiButton v-if="canCreate" variant="outline" class="h-12 w-full justify-start text-base" data-testid="quick-person-new" @click="emit('create')">
      <UserPlus class="size-5 text-primary-600" aria-hidden="true" /> {{ t("quick.person.new") }}
    </UiButton>

    <p v-if="!query.trim() && lookup.results.value.length" class="pt-1 text-xs font-semibold uppercase tracking-wide text-slate-500">
      {{ t("quick.person.recent") }}
    </p>

    <UiSkeletonList v-if="!lookup.loaded.value && !lookup.failed.value" :rows="3" />
    <UiErrorState v-else-if="lookup.failed.value" compact @retry="lookup.search()" />
    <EmptyState
      v-else-if="!lookup.results.value.length && query.trim()"
      bare
      variant="filtered"
      :icon="Search"
      :title="t('quick.person.notFound', { q: query.trim() })"
      :description="canCreate ? t('quick.person.notFoundHint') : undefined"
      @clear="query = ''"
    />
    <EmptyState v-else-if="!lookup.results.value.length" bare :icon="Users" :title="t('quick.person.empty')" />
    <ul v-else class="space-y-2" :aria-busy="lookup.loading.value || undefined" data-testid="quick-person-results">
      <li v-for="person in lookup.results.value" :key="person.id">
        <QuickPersonCard :person="person" @select="emit('select', $event)" />
      </li>
    </ul>
    <p v-if="capped" class="text-center text-xs text-slate-500">
      {{ t("quick.person.capped", { shown: lookup.results.value.length, total: lookup.count.value }) }}
    </p>
  </div>
</template>
