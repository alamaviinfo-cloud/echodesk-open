<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { EyeOff, HeartPulse, Pencil } from "lucide-vue-next";
import type { OrphanHealth } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";
import { healthPatch } from "~/utils/orphanEdit";
import { FUNCTION_DOMAINS } from "~/utils/orphans";
import OrphanFactList, { type OrphanFact } from "~/components/orphans/OrphanFactList.vue";
import OrphanHealthForm from "~/components/orphans/OrphanHealthForm.vue";

// Health (`orphans.health`): special-category data, opened on purpose (each opening is written to the access log)
// and kept only in this tab's memory. Disability is asked by function (Washington Group), never by diagnosis.
const props = defineProps<{ orphanId: string; canEdit: boolean }>();

const { t } = useI18n();
const fmt = useFormat();
const api = useApi();
const toast = useToast();
const orphans = useOrphans();
const health = ref<OrphanHealth | null>(null);
const form = ref<Record<string, unknown>>({});
const editing = ref(false);
const busy = ref(false);

const hide = () => {
  health.value = null;
  form.value = {};
  editing.value = false;
};
watch(() => props.orphanId, hide);
onBeforeUnmount(hide);

async function reveal() {
  busy.value = true;
  try {
    health.value = await orphans.openHealth(props.orphanId);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}

const word = (prefix: string, value: string | null | undefined) => (value ? t(`${prefix}.${value}`) : "");
const facts = computed<OrphanFact[]>(() => {
  const h = health.value;
  if (!h) return [];
  const functioning = FUNCTION_DOMAINS.filter((d) => h.functioning[d] && h.functioning[d] !== "no_difficulty")
    .map((d) => `${t(`orphans.health.domains.${d}`)}: ${t(`orphans.health.levels.${h.functioning[d]}`)}`).join("\n");
  return [
    { label: t("orphans.health.fields.general_health"), value: word("orphans.health.general", h.general_health), testid: "health-general" },
    { label: t("orphans.health.fields.functioning"), value: functioning || (Object.keys(h.functioning).length ? t("orphans.health.noDifficulty") : ""), wide: true },
    { label: t("orphans.health.fields.chronic_illness"), value: h.chronic_illness },
    { label: t("orphans.health.fields.medication"), value: h.medication },
    { label: t("orphans.health.fields.vaccination"), value: word("orphans.health.vaccination", h.vaccination) },
    { label: t("orphans.health.fields.last_checkup"), value: h.last_checkup ? fmt.date(h.last_checkup) : "" },
    { label: t("orphans.health.fields.height_cm"), value: h.height_cm === null ? "" : `${fmt.number(h.height_cm)} cm` },
    { label: t("orphans.health.fields.weight_kg"), value: h.weight_kg === null ? "" : `${fmt.number(Number(h.weight_kg), 0, 1)} kg` },
    { label: t("orphans.health.fields.psychosocial_note"), value: h.psychosocial_note, wide: true },
    { label: t("orphans.health.fields.referrals"), value: h.referrals, wide: true },
    { label: t("orphans.health.fields.caregiver_health"), value: h.caregiver_health, wide: true },
  ];
});

function startEdit() {
  if (!health.value) return;
  form.value = { ...health.value, functioning: { ...health.value.functioning } };
  editing.value = true;
}

async function save() {
  if (!health.value) return;
  const patch = healthPatch(health.value as unknown as Record<string, unknown>, form.value);
  if (!Object.keys(patch).length) return (editing.value = false);
  busy.value = true;
  try {
    await orphans.update(props.orphanId, { health: patch });
    health.value = await orphans.openHealth(props.orphanId);
    editing.value = false;
    toast.success(t("orphans.edit.saved"));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <UiSection :title="t('orphans.health.title')" :description="t('orphans.health.intro')" flush data-testid="orphan-health-tab">
    <template #action>
      <UiButton v-if="!health" size="sm" variant="outline" :loading="busy" data-testid="health-open" @click="reveal"><HeartPulse class="size-4" aria-hidden="true" /> {{ t("orphans.health.open") }}</UiButton>
      <div v-else class="flex gap-v2-8">
        <UiButton v-if="canEdit && !editing" size="sm" variant="outline" data-testid="health-edit" @click="startEdit"><Pencil class="size-4" aria-hidden="true" /> {{ t("common.edit") }}</UiButton>
        <UiButton size="sm" variant="ghost" data-testid="health-hide" @click="hide"><EyeOff class="size-4" aria-hidden="true" /> {{ t("orphans.identity.hide") }}</UiButton>
      </div>
    </template>
    <p v-if="!health" class="text-v2-body-sm text-v2-muted">{{ t("orphans.health.locked") }}</p>
    <form v-else-if="editing" class="space-y-v2-16" data-testid="health-form" @submit.prevent="save">
      <OrphanHealthForm v-model:form="form" />
      <div class="flex justify-end gap-v2-8">
        <UiButton variant="outline" @click="editing = false">{{ t("common.cancel") }}</UiButton>
        <UiButton type="submit" :loading="busy" data-testid="health-save">{{ t("common.save") }}</UiButton>
      </div>
    </form>
    <OrphanFactList v-else :items="facts" />
  </UiSection>
</template>
