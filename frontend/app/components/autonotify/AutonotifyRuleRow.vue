<script setup lang="ts">
import { useId } from "vue";
import { Pencil, RotateCcw, Users } from "lucide-vue-next";
import type { AutoNotifyRule } from "~/types/autonotify";
import { CATEGORY_VARIANT } from "~/utils/autonotify";
import { useAutoNotifyWords } from "~/composables/useAutoNotifyWords";

/**
 * One automatic e-mail: name, when, who, its kind and the on/off switch. For a record (`rule.scope`), what the
 * organization does is shown beside it once the record departs from it, with a way back to it.
 */
const props = defineProps<{
  rule: AutoNotifyRule;
  canManage: boolean;
  busy?: boolean;
}>();
const emit = defineEmits<{ toggle: [on: boolean]; open: []; reset: [] }>();

const { t } = useI18n();
const words = useAutoNotifyWords();
const titleId = useId();
const hintId = useId();
const scoped = computed(() => !!props.rule.scope);
const changed = computed(() => (scoped.value ? props.rule.overridden.scope : props.rule.overridden.org));
/** What the organization does, from the scoped rule's own `org_state` (shown once this record departs from it). */
const orgState = computed(() => {
  const org = props.rule.org_state;
  if (!scoped.value || !changed.value || !org) return "";
  const state = t(org.enabled ? "autonotify.ui.row.on" : "autonotify.ui.row.off");
  const when = words.whenText(props.rule, org.offset_minutes);
  return t("autonotify.ui.row.orgState", { state, when });
});

function onToggle(event: Event) {
  emit("toggle", (event.target as HTMLInputElement).checked);
}
</script>

<template>
  <li class="flex flex-col gap-v2-12 py-v2-16 sm:flex-row sm:items-start" :data-testid="`autonotify-rule-${rule.key}`">
    <label class="flex min-w-0 flex-1 cursor-pointer items-start gap-v2-12">
      <UiSwitch
        :checked="rule.enabled"
        :disabled="!canManage || busy"
        :busy="busy"
        :labelledby="titleId"
        :describedby="hintId"
        testid="autonotify-rule-switch"
        @change="onToggle"
      />
      <span class="min-w-0 space-y-v2-4">
        <span :id="titleId" class="block text-v2-body font-v2-strong text-v2-strong">{{ words.ruleLabel(rule) }}</span>
        <span :id="hintId" class="block text-v2-body-sm text-v2-muted">
          {{ words.whenText(rule) }} · {{ words.audienceLabel(rule) }}
          <template v-if="words.ruleDescription(rule)"> · {{ words.ruleDescription(rule) }}</template>
        </span>
        <span class="flex flex-wrap items-center gap-v2-8">
          <UiBadge :variant="CATEGORY_VARIANT[rule.category]" data-testid="autonotify-category">{{ t(`autonotify.ui.category.${rule.category}`) }}</UiBadge>
          <UiBadge v-if="rule.audience_is_staff"><Users class="size-3" aria-hidden="true" /> {{ t("autonotify.ui.row.staff") }}</UiBadge>
          <UiBadge v-if="changed" variant="primary" data-testid="autonotify-changed">
            {{ t(scoped ? "autonotify.ui.row.changedHere" : "autonotify.ui.row.changed") }}
          </UiBadge>
        </span>
        <span v-if="rule.category === 'transactional'" class="block text-v2-caption text-v2-muted">{{ t("autonotify.ui.category.transactionalHint") }}</span>
        <span v-if="orgState" class="block text-v2-caption text-v2-muted" data-testid="autonotify-org-state">{{ orgState }}</span>
      </span>
    </label>
    <div class="flex flex-wrap items-center gap-v2-8 ps-14 sm:ps-0">
      <UiButton v-if="scoped && changed && canManage" variant="ghost" size="sm" :disabled="busy" data-testid="autonotify-row-reset" @click="emit('reset')">
        <RotateCcw class="size-4" aria-hidden="true" /> {{ t("autonotify.ui.row.backToOrg") }}
      </UiButton>
      <UiButton variant="outline" size="sm" data-testid="autonotify-row-open" @click="emit('open')">
        <Pencil class="size-4" aria-hidden="true" /> {{ t(canManage ? "autonotify.ui.row.edit" : "autonotify.ui.row.view") }}
      </UiButton>
    </div>
  </li>
</template>
