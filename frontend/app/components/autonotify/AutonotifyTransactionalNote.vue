<script setup lang="ts">
import { ShieldAlert } from "lucide-vue-next";

/**
 * The editor's warning on a transactional rule. Such an e-mail goes without opt-out, daily cap or quiet hours because it
 * only tells people about something they did or that changed for them; promotion in it (a campaign, a call to donate)
 * would make it a commercial message that needs consent. The server does not read the text, so the editor says it.
 */
const { t } = useI18n();
</script>

<template>
  <div
    class="flex items-start gap-v2-8 rounded-v2-md border border-v2-waiting-border bg-v2-waiting-surface p-v2-12 text-v2-body-sm text-v2-waiting"
    role="note"
    data-testid="autonotify-transactional-note"
  >
    <ShieldAlert class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
    <p>
      <strong class="font-v2-strong">{{ t("autonotify.ui.editor.transactionalTitle") }}</strong>
      {{ t("autonotify.ui.editor.transactionalNote") }}
    </p>
  </div>
</template>
