<script setup lang="ts">
import { applicationFormScope } from "~/utils/autonotify";

/**
 * A volunteer form's automatic e-mails: the volunteer applications' rules as they apply to this form (received,
 * welcome, the staff notices, the document request and its reminder), each with a way back to the organization's
 * setting, and what was sent about its applications. Changes need `autonotify.manage`.
 */
const props = defineProps<{ charityId: string; formId: string }>();

const { t } = useI18n();
const charity = useCharity();
const canManage = computed(() => charity.hasPermission("autonotify.manage"));
const scope = computed(() => applicationFormScope(props.formId));
</script>

<template>
  <div class="space-y-v2-24" data-testid="form-autonotify">
    <p class="text-v2-body-sm text-v2-muted">{{ t("autonotify.ui.applicationForm.intro") }}</p>
    <AutonotifyRuleList :charity-id="charityId" :can-manage="canManage" module="volunteers" :scope="scope" />
    <UiSection :title="t('autonotify.ui.applicationForm.logTitle')" :description="t('autonotify.ui.applicationForm.logDescription')">
      <AutonotifySendLog :charity-id="charityId" module="volunteers" :fixed="{ scope }" />
    </UiSection>
  </div>
</template>
