<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { ImagePlus, Pencil, Trash2 } from "lucide-vue-next";
import type { OrphanMedia } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";
import { FACELESS_KINDS } from "~/utils/orphans";
import OrphanMediaModal from "~/components/orphans/OrphanMediaModal.vue";

// Images: the ID photo (for the file only) and images that never show a face (a drawing, hands, from behind, from
// afar). Location data is stripped on upload; there is no face recognition. An image may be approved for use outside
// the file only while an image-use consent is in force.
const props = defineProps<{ orphanId: string; canEdit: boolean }>();
const emit = defineEmits<{ changed: [] }>();

const { t } = useI18n();
const fmt = useFormat();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const orphans = useOrphans();
const items = ref<OrphanMedia[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const modal = ref<{ media: OrphanMedia | null } | null>(null);
const hasIdPhoto = computed(() => items.value.some((m) => m.kind === "id_photo"));

async function load() {
  state.value = items.value.length ? "ready" : "loading";
  try {
    items.value = await orphans.media(props.orphanId);
    state.value = "ready";
  } catch (err) {
    error.value = api.resolveError(err);
    state.value = "error";
  }
}
watch(() => props.orphanId, () => { items.value = []; void load(); }, { immediate: true });
onBeforeUnmount(() => (items.value = []));

function saved() {
  modal.value = null;
  emit("changed");
  void load();
}

async function setApproved(media: OrphanMedia, box: HTMLInputElement) {
  try {
    const next = await orphans.updateMedia(props.orphanId, media.id, { approved: box.checked });
    items.value = items.value.map((m) => (m.id === next.id ? next : m));
  } catch (err) {
    // A refused approval (no image-use consent, an ID photo) must not stay ticked: the record did not change, so
    // nothing re-renders the box by itself.
    box.checked = media.approved;
    toast.error(api.resolveError(err));
  }
}

async function remove(media: OrphanMedia) {
  if (!(await dialog.confirm({ message: t("orphans.media.removeConfirm"), danger: true, confirmText: t("common.delete") }))) return;
  try {
    await orphans.deleteMedia(props.orphanId, media.id);
    saved();
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

const meta = (m: OrphanMedia) => [
  m.captured_on ? t("orphans.media.captured", { date: fmt.date(m.captured_on) }) : "",
  m.expires_on ? t("orphans.media.expires", { date: fmt.date(m.expires_on) }) : "",
  m.consent_id ? t("orphans.media.withConsent") : FACELESS_KINDS.includes(m.kind) ? t("orphans.media.noConsent") : "",
].filter(Boolean).join(" · ");
</script>

<template>
  <UiSection :title="t('orphans.media.title')" :description="t('orphans.media.intro')" flush data-testid="orphan-media-tab">
    <template v-if="canEdit" #action>
      <UiButton size="sm" variant="outline" data-testid="media-add" @click="modal = { media: null }"><ImagePlus class="size-4" aria-hidden="true" /> {{ t("orphans.media.add") }}</UiButton>
    </template>
    <UiSkeletonList v-if="state === 'loading'" :rows="2" variant="cards" />
    <UiErrorState v-else-if="state === 'error'" compact :message="error" @retry="load" />
    <p v-else-if="!items.length" class="text-v2-body-sm text-v2-muted">{{ t("orphans.media.empty") }}</p>
    <ul v-else class="grid grid-cols-[repeat(auto-fill,minmax(min(12rem,100%),1fr))] gap-v2-16">
      <li v-for="m in items" :key="m.id" class="space-y-v2-8" :data-testid="`media-${m.id}`">
        <img :src="m.url" :alt="t(`orphans.mediaKinds.${m.kind}`)" class="aspect-square w-full rounded-v2-md border border-v2-border object-cover" loading="lazy" referrerpolicy="no-referrer" />
        <div class="flex flex-wrap items-center gap-v2-4">
          <span class="text-v2-body-sm font-v2-strong">{{ t(`orphans.mediaKinds.${m.kind}`) }}</span>
          <UiStatusBadge v-if="m.expired" family="problem" :label="t('orphans.media.expired')" />
        </div>
        <p class="text-v2-caption text-v2-muted">{{ meta(m) }}</p>
        <div v-if="canEdit" class="flex flex-wrap items-center gap-v2-4">
          <label v-if="FACELESS_KINDS.includes(m.kind)" class="flex min-h-10 items-center gap-v2-8 text-v2-body-sm">
            <input type="checkbox" class="size-4" :checked="m.approved" data-testid="media-approve" @change="setApproved(m, $event.target as HTMLInputElement)" />
            {{ t("orphans.media.approved") }}
          </label>
          <UiIconButton size="sm" variant="ghost" :label="t('common.edit')" data-testid="media-edit" @click="modal = { media: m }"><Pencil class="size-4" aria-hidden="true" /></UiIconButton>
          <UiIconButton size="sm" variant="ghost" :label="t('common.delete')" data-testid="media-delete" @click="remove(m)"><Trash2 class="size-4" aria-hidden="true" /></UiIconButton>
        </div>
      </li>
    </ul>
    <OrphanMediaModal v-if="modal" :orphan-id="orphanId" :media="modal.media" :has-id-photo="hasIdPhoto" @saved="saved" @close="modal = null" />
  </UiSection>
</template>
