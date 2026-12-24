<script setup lang="ts">
import { MailCheck } from "lucide-vue-next";
import type { AutoNotifyRule } from "~/types/autonotify";
import { groupRules } from "~/utils/autonotify";
import { useAutoNotifyRules } from "~/composables/useAutoNotify";
import { useAutoNotifyWords } from "~/composables/useAutoNotifyWords";

/**
 * The automatic e-mails grouped by module and record kind, or one record's view of them (`scope`: each rule carries the
 * organization's own state). Switching and the editor need `autonotify.manage` (`canManage`); the server checks again.
 */
const props = defineProps<{ charityId: string; canManage: boolean; module?: string; scope?: string }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const words = useAutoNotifyWords();
const ctl = useAutoNotifyRules(props.charityId, { module: props.module, scope: props.scope });
const groups = computed(() => groupRules(ctl.rules.value));
const busyKey = ref("");
const editingKey = ref("");
const editing = computed(() => ctl.rules.value.find((rule) => rule.key === editingKey.value) ?? null);

onMounted(() => void ctl.load());

async function run(rule: AutoNotifyRule, action: () => Promise<unknown>, done: string) {
  busyKey.value = rule.key;
  try {
    await action();
    toast.success(t(done));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busyKey.value = "";
  }
}

async function toggle(rule: AutoNotifyRule, on: boolean) {
  // Turning off a confirmation or a change notice means people stop hearing about their own registration.
  if (!on && rule.category === "transactional") {
    const ok = await dialog.confirm({ message: t("autonotify.ui.row.offTransactional"), confirmText: t("autonotify.ui.row.turnOff"), danger: true });
    if (!ok) return;
  }
  await run(rule, () => ctl.update(rule.key, { enabled: on }), on ? "autonotify.ui.saved.on" : "autonotify.ui.saved.off");
}

async function backToOrg(rule: AutoNotifyRule) {
  if (!(await dialog.confirm({ message: t("autonotify.ui.row.backToOrgConfirm"), confirmText: t("autonotify.ui.row.backToOrg") }))) return;
  await run(rule, () => ctl.reset(rule.key), "autonotify.ui.saved.reset");
}
</script>

<template>
  <div class="space-y-v2-24" data-testid="autonotify-rules">
    <UiSkeletonList v-if="ctl.state.value === 'loading' && !ctl.rules.value.length" variant="list" :rows="4" />
    <UiErrorState v-else-if="ctl.state.value === 'error'" :message="ctl.error.value" @retry="ctl.load()" />
    <EmptyState
      v-else-if="!ctl.rules.value.length"
      :icon="MailCheck"
      :title="t('autonotify.ui.empty.title')"
      :description="t(scope ? 'autonotify.ui.empty.scoped' : 'autonotify.ui.empty.description')"
    />
    <template v-else>
      <p v-if="!canManage" class="text-v2-body-sm text-v2-muted" role="note" data-testid="autonotify-readonly">{{ t("autonotify.ui.readOnly") }}</p>
      <UiSection
        v-for="(group, index) in groups"
        :key="group.module ?? 'core'"
        :title="words.moduleLabel(group.module)"
        :flush="index === 0"
      >
        <div v-for="kind in group.kinds" :key="kind.recordKind" class="mb-v2-16 last:mb-0">
          <h3 class="text-v2-body-sm font-v2-strong text-v2-muted">{{ words.kindLabel(kind.recordKind, kind.labelKey) }}</h3>
          <ul class="divide-y divide-v2-border">
            <AutonotifyRuleRow
              v-for="rule in kind.rules"
              :key="rule.key"
              :rule="rule"
              :can-manage="canManage"
              :busy="busyKey === rule.key"
              @toggle="(on: boolean) => toggle(rule, on)"
              @open="editingKey = rule.key"
              @reset="backToOrg(rule)"
            />
          </ul>
        </div>
      </UiSection>
    </template>
    <AutonotifyRuleEditor
      v-if="editing"
      :rule="editing"
      :ctl="ctl"
      :can-manage="canManage"
      @close="editingKey = ''"
    />
  </div>
</template>
