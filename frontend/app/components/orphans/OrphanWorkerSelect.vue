<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import type { PersonRef } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";

// The file's responsible field worker (a user id). Staff who may edit a file are listed for `members.view` holders
// (`orphans.workers()`); anyone else can still take the file themselves ("Bana ata") or leave it unassigned.
const model = defineModel<string | null>({ required: true });
defineProps<{ disabled?: boolean }>();

const { t } = useI18n();
const charity = useCharity();
const orphans = useOrphans();
const current = useCurrentUser();
const staff = ref<PersonRef[]>([]);

onMounted(async () => {
  void current.ensure();
  if (charity.hasPermission("members.view")) staff.value = await orphans.workers().catch(() => []);
});

const options = computed(() => {
  const me = current.user.value;
  const list = staff.value.map((p) => ({ value: p.id, label: p.id === me?.id ? `${p.name} (${t("orphans.form.me")})` : p.name }));
  if (me && !list.some((o) => o.value === me.id)) list.unshift({ value: me.id, label: t("orphans.form.assignMe") });
  if (model.value && !list.some((o) => o.value === model.value)) list.push({ value: model.value, label: t("orphans.form.currentWorker") });
  return list;
});
</script>

<template>
  <UiSelect
    :model-value="model ?? ''"
    :options="options"
    :placeholder="t('orphans.list.noWorker')"
    :disabled="disabled"
    data-testid="orphan-worker-select"
    @update:model-value="model = $event || null"
  />
</template>
