<script setup lang="ts">
import { computed, ref } from "vue";
import { ArrowDown, ArrowUp, Plus } from "lucide-vue-next";
import type { CustomFieldInput, OrphanCustomField } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";
import OrphanCustomFieldModal from "~/components/orphans/custom/OrphanCustomFieldModal.vue";

// The organization's own fields for the child file and the household. Each shows on the file, in the list filter
// (choices, yes/no), the export and the table import (its label is the column header). Retiring hides a field and keeps
// its values; deleting is only for a field no record holds a value of. Read with the programme permission, changed
// with `orphans.settings`.
const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const charity = useCharity();
const orphans = useOrphans();

const fields = ref<OrphanCustomField[] | null>(null);
const error = ref<string | null>(null);
const busy = ref(false);
const editing = ref<OrphanCustomField | null>(null);
const modalOpen = ref(false);
const canChange = computed(() => charity.hasPermission("orphans.settings"));

async function load() {
  try {
    fields.value = await orphans.customFields(true);
    error.value = null;
  } catch (err) {
    error.value = api.resolveError(err);
  }
}
void load();

const groups = computed(() =>
  (["file", "household"] as const).map((target) => ({
    target,
    items: (fields.value ?? []).filter((f) => f.target === target).sort((a, b) => a.sort_order - b.sort_order),
  })),
);

function open(field: OrphanCustomField | null) {
  editing.value = field;
  modalOpen.value = true;
}

async function run(action: () => Promise<unknown>, done: string) {
  busy.value = true;
  try {
    await action();
    toast.success(t(done));
    await load();
    return true;
  } catch (err) {
    toast.error(api.resolveError(err));
    return false;
  } finally {
    busy.value = false;
  }
}

async function save(body: CustomFieldInput) {
  const field = editing.value;
  const ok = await run(() => (field ? orphans.updateCustomField(field.id, body) : orphans.createCustomField(body)), "orphanFields.settings.saved");
  if (ok) modalOpen.value = false;
}

const retire = (field: OrphanCustomField) =>
  run(() => orphans.updateCustomField(field.id, { retired: !field.retired }), field.retired ? "orphanFields.settings.restored" : "orphanFields.settings.retiredDone");

async function remove(field: OrphanCustomField) {
  const asked = await dialog.confirm({ message: t("orphanFields.settings.deleteConfirm"), danger: true, confirmText: t("common.delete"), subject: field.label });
  if (asked) await run(() => orphans.removeCustomField(field.id), "orphanFields.settings.deleted");
}

async function move(items: OrphanCustomField[], index: number, step: -1 | 1) {
  const all = groups.value.flatMap((g) => g.items);
  const ids = items.map((f) => f.id);
  [ids[index], ids[index + step]] = [ids[index + step]!, ids[index]!];
  const others = all.filter((f) => !ids.includes(f.id)).map((f) => f.id);
  await run(() => orphans.reorderCustomFields(items[0]?.target === "file" ? [...ids, ...others] : [...others, ...ids]), "orphanFields.settings.saved");
}
</script>

<template>
  <UiSection :title="t('orphanFields.settings.title')" :description="t('orphanFields.settings.hint')" :level="2" flush data-testid="orphan-custom-fields">
    <template v-if="canChange" #action>
      <UiButton size="sm" data-testid="custom-field-add" @click="open(null)"><Plus class="size-4" aria-hidden="true" /> {{ t("orphanFields.settings.add") }}</UiButton>
    </template>
    <UiErrorState v-if="error && !fields" :message="error" @retry="load" />
    <UiSkeletonList v-else-if="!fields" :rows="4" variant="list" />
    <div v-else class="space-y-v2-16">
      <p v-if="!canChange" class="text-v2-body-sm text-v2-muted">{{ t("orphanFields.settings.readOnly") }}</p>
      <div v-for="group in groups" :key="group.target">
        <h3 class="mb-v2-8 text-v2-body-sm font-semibold text-v2-text">{{ t(`orphanFields.targets.${group.target}`) }}</h3>
        <p v-if="!group.items.length" class="text-v2-body-sm text-v2-muted">{{ t("orphanFields.settings.empty") }}</p>
        <ul v-else class="divide-y divide-v2-border rounded-v2-md border border-v2-border">
          <li v-for="(field, index) in group.items" :key="field.id" class="flex flex-wrap items-center gap-v2-8 p-v2-12" :class="field.retired ? 'opacity-60' : ''" :data-testid="`custom-field-${field.key}`">
            <div class="min-w-0 flex-1">
              <p class="text-v2-body font-v2-strong text-v2-strong">{{ field.label }}</p>
              <p class="text-v2-caption text-v2-muted">
                {{ [t(`orphanFields.types.${field.field_type}`), field.section, field.required ? t("orphanFields.settings.requiredShort") : "", field.sensitive ? t("orphanFields.settings.sensitiveShort") : "", field.retired ? t("orphanFields.settings.retired") : "", t("orphanFields.settings.values", { n: field.value_count ?? 0 }, field.value_count ?? 0)].filter(Boolean).join(" · ") }}
                <code class="ms-v2-4">{{ field.column }}</code>
              </p>
            </div>
            <template v-if="canChange">
              <UiIconButton :label="t('orphanFields.settings.up')" size="sm" :disabled="busy || index === 0" @click="move(group.items, index, -1)"><ArrowUp class="size-4" /></UiIconButton>
              <UiIconButton :label="t('orphanFields.settings.down')" size="sm" :disabled="busy || index === group.items.length - 1" @click="move(group.items, index, 1)"><ArrowDown class="size-4" /></UiIconButton>
              <UiButton size="sm" variant="outline" :disabled="busy" @click="open(field)">{{ t("common.edit") }}</UiButton>
              <UiButton size="sm" variant="outline" :disabled="busy" :data-testid="`custom-field-retire-${field.key}`" @click="retire(field)">{{ field.retired ? t("orphanFields.settings.restore") : t("orphanFields.settings.retire") }}</UiButton>
              <UiButton v-if="!field.value_count" size="sm" variant="ghost" :disabled="busy" @click="remove(field)">{{ t("common.delete") }}</UiButton>
            </template>
          </li>
        </ul>
      </div>
    </div>
    <OrphanCustomFieldModal :open="modalOpen" :field="editing" :busy="busy" @save="save" @close="modalOpen = false" />
  </UiSection>
</template>
