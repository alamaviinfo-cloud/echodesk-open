<script setup lang="ts">
import { Check, Code2, Copy, RefreshCw } from "lucide-vue-next";
import type { ApplicationForm } from "~/types/applications";
import { embedSnippet, publicFormUrl, statusPageUrl } from "~/utils/applicationForms";
import { isClient } from "~/utils/env";

// Share a form: link + QR (PublicLinkCard), an <iframe> for the charity's website, the status page link.
const props = defineProps<{ form: ApplicationForm | null; charityId: string; canEdit: boolean }>();
const emit = defineEmits<{ close: []; updated: [form: ApplicationForm] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const origin = isClient ? window.location.origin : "";
const copied = ref(false);
const rotating = ref(false);

const url = computed(() => (props.form ? publicFormUrl(origin, props.form.public_token) : ""));
const snippet = computed(() => (props.form ? embedSnippet(origin, props.form.public_token, props.form.title) : ""));

async function copySnippet() {
  try {
    await navigator.clipboard.writeText(snippet.value);
    copied.value = true;
    setTimeout(() => (copied.value = false), 2000);
  } catch {
    toast.info(t("publicLink.copyManually"));
  }
}

async function rotate() {
  if (!props.form) return;
  const ok = await dialog.confirm({ message: t("applications.share.rotateConfirm"), danger: true, confirmText: t("applications.share.rotate") });
  if (!ok) return;
  rotating.value = true;
  try {
    emit("updated", await api.post<ApplicationForm>(`/charities/${props.charityId}/application-forms/${props.form.id}/regenerate-token`));
    toast.success(t("applications.share.rotated"));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    rotating.value = false;
  }
}
</script>

<template>
  <UiModal :open="!!form" :title="t('applications.share.title')" :description="form?.title" size="lg" :guard="false" @close="emit('close')">
    <div v-if="form" class="space-y-5">
      <p v-if="!form.is_active" class="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">{{ t("applications.share.inactive") }}</p>
      <PublicLinkCard :url="url" :title="t('applications.share.linkTitle')" :description="t('applications.share.linkHint')" :download-name="`application-${form.public_token.slice(0, 6)}`" />
      <section class="space-y-2">
        <h3 class="flex items-center gap-2 text-sm font-semibold"><Code2 class="size-4" aria-hidden="true" /> {{ t("applications.share.embedTitle") }}</h3>
        <p class="text-sm text-muted-foreground">{{ t("applications.share.embedHint") }}</p>
        <textarea
          :value="snippet"
          readonly
          rows="7"
          :aria-label="t('applications.share.embedTitle')"
          class="w-full rounded-lg border border-input bg-muted/40 p-3 font-mono text-xs text-slate-700"
          data-testid="share-embed"
          @focus="($event.target as HTMLTextAreaElement).select()"
        />
        <UiButton size="sm" variant="outline" data-testid="share-embed-copy" @click="copySnippet">
          <Check v-if="copied" class="size-4 text-emerald-600" aria-hidden="true" />
          <Copy v-else class="size-4" aria-hidden="true" />
          {{ copied ? t("publicLink.copied") : t("applications.share.copyEmbed") }}
        </UiButton>
      </section>
      <p class="text-sm text-slate-600">
        {{ t("applications.share.statusHint") }}
        <a :href="statusPageUrl(origin)" target="_blank" rel="noopener" class="font-medium text-primary-700 underline underline-offset-2">{{ statusPageUrl(origin) }}</a>
      </p>
    </div>
    <template v-if="canEdit" #footer>
      <UiButton variant="ghost" :loading="rotating" data-testid="share-rotate" @click="rotate">
        <RefreshCw class="size-4" aria-hidden="true" /> {{ t("applications.share.rotate") }}
      </UiButton>
    </template>
  </UiModal>
</template>
