<script setup lang="ts">
import { onBeforeUnmount } from "vue";
import { RefreshCw, Send } from "lucide-vue-next";
import type { ApiError } from "~/types";
import type { AutoNotifyLocale, AutoNotifyPreview, AutoNotifyPreviewInput, AutoNotifyRule, AutoNotifyTextField } from "~/types/autonotify";
import type { AutoNotifyApi } from "~/composables/useAutoNotify";

/**
 * The mail as a person would get it, with sample values (`POST …/preview`), in the language being edited and with
 * its unsaved text. The server's HTML is shown only inside a sandboxed frame (no scripts, no same origin), never
 * put into the page. The test button mails it to the person's own verified address (`send-test`, a few per person).
 */
const props = defineProps<{
  rule: AutoNotifyRule;
  client: AutoNotifyApi;
  locale: AutoNotifyLocale;
  /** The language's unsaved fields; only those that differ from the saved text are sent. */
  draft: Record<AutoNotifyTextField, string>;
  /** The draft has a problem the server would refuse: the preview waits for it to be fixed. */
  blocked: boolean;
  canManage: boolean;
}>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const preview = ref<AutoNotifyPreview | null>(null);
const loading = ref(false);
const failure = ref("");
const mode = ref<"html" | "text">("html");
const sending = ref(false);
const sentTo = ref("");
let timer: ReturnType<typeof setTimeout> | undefined;
let latest = 0;

function input(): AutoNotifyPreviewInput {
  const saved = props.rule.templates[props.locale];
  const draft: Partial<Record<AutoNotifyTextField, string>> = {};
  for (const field of Object.keys(props.draft) as AutoNotifyTextField[]) {
    if (props.draft[field].trim() !== saved[field]) draft[field] = props.draft[field];
  }
  return Object.keys(draft).length ? { locale: props.locale, draft } : { locale: props.locale };
}

async function load() {
  if (props.blocked) return;
  const call = ++latest;
  loading.value = true;
  try {
    const result = await props.client.preview(props.rule.key, input(), props.rule.scope);
    if (call !== latest) return;
    preview.value = result;
    failure.value = "";
  } catch (err) {
    if (call === latest) failure.value = api.resolveError(err);
  } finally {
    if (call === latest) loading.value = false;
  }
}

// Live: a short pause after typing, at once when the language or the rule changes.
watch(() => [props.locale, props.rule], () => void load(), { immediate: true });
watch(() => props.draft, () => {
  clearTimeout(timer);
  timer = setTimeout(() => void load(), 800);
}, { deep: true });
onBeforeUnmount(() => clearTimeout(timer));

async function sendTest() {
  sending.value = true;
  sentTo.value = "";
  try {
    const result = await props.client.sendTest(props.rule.key, input(), props.rule.scope);
    sentTo.value = result.sent_to;
    toast.success(t("autonotify.ui.preview.sent", { address: result.sent_to }));
  } catch (err) {
    toast.error((err as ApiError)?.status === 429 ? t("autonotify.ui.preview.tooMany") : api.resolveError(err));
  } finally {
    sending.value = false;
  }
}
</script>

<template>
  <section class="space-y-v2-12" :aria-label="t('autonotify.ui.preview.title')" data-testid="autonotify-preview">
    <div class="flex flex-wrap items-center gap-v2-8">
      <h3 class="me-auto text-v2-body-sm font-v2-strong text-v2-strong">{{ t("autonotify.ui.preview.title") }}</h3>
      <div role="group" :aria-label="t('autonotify.ui.preview.mode')" class="inline-flex gap-v2-4">
        <UiButton v-for="option in (['html', 'text'] as const)" :key="option" size="sm" :variant="mode === option ? 'secondary' : 'ghost'" :aria-pressed="mode === option" @click="mode = option">
          {{ t(`autonotify.ui.preview.${option}`) }}
        </UiButton>
      </div>
      <UiIconButton :label="t('autonotify.ui.preview.refresh')" variant="ghost" size="sm" :disabled="blocked || loading" data-testid="autonotify-preview-refresh" @click="load">
        <RefreshCw class="size-4" />
      </UiIconButton>
    </div>
    <p v-if="blocked" class="text-v2-caption text-v2-muted" role="note">{{ t("autonotify.ui.preview.blocked") }}</p>
    <p v-else-if="failure" class="text-v2-caption text-v2-problem" role="alert" data-testid="autonotify-preview-error">{{ failure }}</p>
    <UiSkeleton v-if="loading && !preview" class="h-64 w-full" />
    <div v-else-if="preview" class="space-y-v2-8" :aria-busy="loading || undefined">
      <p class="text-v2-body-sm text-v2-text" :dir="locale === 'ar' ? 'rtl' : undefined" data-testid="autonotify-preview-subject">
        <span class="text-v2-muted">{{ t("autonotify.ui.preview.subject") }}</span> {{ preview.subject }}
      </p>
      <iframe
        v-if="mode === 'html'"
        :srcdoc="preview.body_html"
        sandbox=""
        referrerpolicy="no-referrer"
        :title="t('autonotify.ui.preview.frame')"
        class="h-[28rem] w-full rounded-v2-md border border-v2-border bg-v2-surface"
        data-testid="autonotify-preview-frame"
      />
      <pre v-else class="max-h-96 overflow-auto whitespace-pre-wrap rounded-v2-md border border-v2-border bg-v2-subtle p-v2-12 font-sans text-v2-body-sm text-v2-text" :dir="locale === 'ar' ? 'rtl' : undefined" data-testid="autonotify-preview-text">{{ preview.body_text }}</pre>
    </div>
    <div v-if="canManage" class="flex flex-wrap items-center gap-v2-8">
      <UiButton variant="outline" size="sm" :loading="sending" :disabled="blocked" data-testid="autonotify-send-test" @click="sendTest">
        <Send class="size-4" aria-hidden="true" /> {{ t("autonotify.ui.preview.sendTest") }}
      </UiButton>
      <span class="text-v2-caption text-v2-muted" aria-live="polite" data-testid="autonotify-send-test-result">
        {{ sentTo ? t("autonotify.ui.preview.sent", { address: sentTo }) : t("autonotify.ui.preview.sendTestHint") }}
      </span>
    </div>
  </section>
</template>
