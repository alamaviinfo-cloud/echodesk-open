<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import type { MediaKind, OrphanConsent, OrphanMedia } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";
import { MEDIA_KINDS, FACELESS_KINDS, choiceOptions } from "~/utils/orphans";
import { isRetryableUpload } from "~/utils/uploadErrors";

// A new image (kind, file, when it was taken, until when it may be used, the image-use consent it rests on) or the
// details of one already kept. Pictures pass the upload pipeline: viruses checked, location data removed.
const props = defineProps<{ orphanId: string; media: OrphanMedia | null; hasIdPhoto: boolean }>();
const emit = defineEmits<{ saved: []; close: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const orphans = useOrphans();
const kind = ref<MediaKind>(props.media?.kind ?? "drawing");
const file = ref<File | null>(null);
const capturedOn = ref(props.media?.captured_on ?? "");
const expiresOn = ref(props.media?.expires_on ?? "");
const consentId = ref(props.media?.consent_id ?? "");
const note = ref(props.media?.note ?? "");
const consents = ref<OrphanConsent[]>([]);
const busy = ref(false);

onMounted(async () => {
  consents.value = (await orphans.consents(props.orphanId).catch(() => [])).filter((c) => c.purpose === "image_use" && c.in_force);
});

const safe = computed(() => FACELESS_KINDS.includes(kind.value));
const kinds = computed(() => choiceOptions(t, "orphans.mediaKinds", MEDIA_KINDS.filter((k) => k !== "id_photo" || !props.hasIdPhoto || props.media?.kind === "id_photo")));
const fmt = useFormat();
const consentOptions = computed(() => consents.value.map((c) => ({ value: c.id, label: [c.given_by_name || t(`orphans.legalRep.${c.given_by_type}`), fmt.date(c.given_on)].join(" · ") })));
const ready = computed(() => !!props.media || !!file.value);

async function save() {
  if (!ready.value || busy.value) return;
  busy.value = true;
  const details = { captured_on: capturedOn.value || null, expires_on: expiresOn.value || null, consent_id: safe.value ? consentId.value || null : null, note: note.value.trim() };
  try {
    if (props.media) await orphans.updateMedia(props.orphanId, props.media.id, details);
    else await orphans.uploadMedia(props.orphanId, { file: file.value!, kind: kind.value, ...details });
    toast.success(t("orphans.edit.saved"));
    emit("saved");
  } catch (err) {
    toast.error(isRetryableUpload(err) ? t("orphans.documents.uploadRetry") : api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <UiModal open size="md" :title="media ? t('orphans.media.editTitle') : t('orphans.media.add')" @close="emit('close')">
    <form class="space-y-v2-12" data-testid="orphan-media-form" @submit.prevent="save">
      <UiFormField v-if="!media" :label="t('orphans.media.kind')" :hint="t('orphans.media.kindHint')">
        <UiSelect v-model="kind" :options="kinds" data-testid="media-kind" />
      </UiFormField>
      <UiFormField v-if="!media" :label="t('orphans.media.file')" required>
        <UiFileUpload v-model="file" accept="image/*" :max-size-mb="10" :busy="busy" data-testid="media-file" />
      </UiFormField>
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('orphans.media.capturedOn')"><UiInput v-model="capturedOn" type="date" /></UiFormField>
        <UiFormField :label="t('orphans.media.expiresOn')"><UiInput v-model="expiresOn" type="date" /></UiFormField>
      </div>
      <UiFormField v-if="safe" :label="t('orphans.media.consent')" :hint="consents.length ? t('orphans.media.consentHint') : t('orphans.media.noImageConsent')">
        <UiSelect v-model="consentId" :placeholder="t('orphans.form.choose')" :options="consentOptions" data-testid="media-consent" />
      </UiFormField>
      <UiFormField :label="t('orphans.documents.note')"><UiInput v-model="note" maxlength="300" /></UiFormField>
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton :disabled="!ready" :loading="busy" data-testid="media-save" @click="save">{{ t("common.save") }}</UiButton>
    </template>
  </UiModal>
</template>
