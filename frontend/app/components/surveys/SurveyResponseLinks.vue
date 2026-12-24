<script setup lang="ts">
import { computed, ref } from "vue";
import { Link2Off, Search } from "lucide-vue-next";
import type { ResponseDetail } from "~/types/surveys";
import { useBeneficiaryLookup } from "~/composables/useBeneficiaryLookup";
import type { ResponseLinkPatch } from "~/composables/useSurveysApi";

/** What a response is filed under (person, household); managers link, relink or unlink. */
const props = defineProps<{ response: ResponseDetail; canManage: boolean; busy: boolean }>();
const emit = defineEmits<{ patch: [body: ResponseLinkPatch] }>();
const { t } = useI18n();
const charity = useCharity();
const modules = useModules();
const query = ref("");
const lookup = useBeneficiaryLookup(query, { limit: 5 });
const canLookup = computed(() => props.canManage && modules.hasModule("beneficiaries") && charity.hasPermission("beneficiaries.view"));

function link(item: { id: string; household_id: string | null }) {
  emit("patch", { beneficiary_id: item.id, household_id: item.household_id });
  query.value = "";
}
</script>

<template>
  <section class="space-y-3" data-testid="survey-response-links">
    <h3 class="text-sm font-semibold">{{ t("surveys.responses.links") }}</h3>
    <dl class="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 text-sm">
      <template v-for="kind in (['beneficiary', 'household'] as const)" :key="kind">
        <dt class="text-muted-foreground">{{ t(`surveys.responses.${kind}`) }}</dt>
        <dd class="min-w-0 truncate">
          <NuxtLink v-if="response[kind] && kind === 'beneficiary'" :to="`/beneficiaries/${response[kind]!.id}`" class="text-primary underline underline-offset-2">{{ response[kind]!.name }}</NuxtLink>
          <span v-else>{{ response[kind]?.name || "—" }}</span>
        </dd>
        <UiIconButton v-if="canManage && response[kind]" size="sm" :label="t('surveys.responses.unlink')" :disabled="busy" @click="emit('patch', kind === 'beneficiary' ? { beneficiary_id: null, household_id: null } : { household_id: null })">
          <Link2Off class="size-4" />
        </UiIconButton>
        <span v-else />
      </template>
    </dl>
    <div v-if="canLookup && !response.beneficiary" class="space-y-1.5">
      <div class="relative">
        <Search class="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
        <UiInput v-model="query" type="search" class="ps-9" :placeholder="t('surveys.responses.linkPerson')" :aria-label="t('surveys.responses.linkPerson')" />
      </div>
      <ul v-if="query && lookup.results.value.length" class="divide-y divide-border rounded-lg border border-border">
        <li v-for="item in lookup.results.value" :key="item.id">
          <button type="button" class="flex min-h-10 w-full items-center gap-2 px-3 text-start text-sm hover:bg-muted" :disabled="busy" @click="link(item)">
            <span class="min-w-0 flex-1 truncate">{{ item.full_name }}</span><span class="text-muted-foreground" dir="ltr">{{ item.code }}</span>
          </button>
        </li>
      </ul>
    </div>
  </section>
</template>
