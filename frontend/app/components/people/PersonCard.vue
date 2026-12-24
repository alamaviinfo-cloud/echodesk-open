<script setup lang="ts">
import { computed } from "vue";
import DetailShell from "~/components/DetailShell.vue";
import DetailShellFacts, { type DetailFact } from "~/components/DetailShellFacts.vue";
import type { TabItem } from "~/components/ui/Tabs.vue";
import { familyOfPerson, PEOPLE_KINDS, type PeopleKindKey } from "~/utils/peopleKinds";

/**
 * The person card: name, status, one primary action and "⋯", the info strip, then the tabs. A people page passes its
 * record's name, raw status, facts and tabs; the kind's definition gives the icon, back link and status words. Panels
 * are `#tab-<key>`.
 */
const props = withDefaults(defineProps<{
  kind: PeopleKindKey;
  recordId: string;
  charityId?: string;
  title: string;
  status: string;
  facts?: DetailFact[];
  tabs: TabItem[];
  primary?: string | string[];
  /** Passed to `DetailShell`: only this many actions stay outside "⋯" on wide screens. */
  wideKeep?: number;
}>(), { facts: () => [], primary: undefined, wideKeep: undefined });

const { t } = useI18n();
const def = computed(() => PEOPLE_KINDS[props.kind]);
const statusBadge = computed(() => ({ family: familyOfPerson(def.value, props.status), label: t(def.value.statusLabelKey(props.status)) }));
</script>

<template>
  <DetailShell
    :title="title"
    :icon="def.icon"
    :back-to="def.listPath"
    :back-label="t(`${def.labels}.title`)"
    :status="statusBadge"
    :facts="facts"
    :tabs="tabs"
    :primary="primary"
    :wide-keep="wideKeep"
    :id-prefix="`person-${kind}`"
    :echo-id="recordId"
    data-testid="person-card"
  >
    <template v-if="$slots.actions" #actions><slot name="actions" /></template>
    <template #facts>
      <DetailShellFacts :status="statusBadge" :facts="facts" />
    </template>
    <template v-for="tab in tabs" :key="tab.key" #[`tab-${tab.key}`]>
      <slot :name="`tab-${tab.key}`" />
    </template>
  </DetailShell>
</template>
