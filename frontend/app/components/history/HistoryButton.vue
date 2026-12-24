<script setup lang="ts">
import { History } from "lucide-vue-next";
import { canViewRecordHistory } from "~/utils/history";

// Opens the record's change history. Shown to people who see the whole history or may view this kind of record.
// `label`: the button's words where the usual ones would repeat its surroundings (a history tab).
const props = defineProps<{ rootModel: string; rootId: string; title?: string; label?: string }>();

const emit = defineEmits<{ reverted: [] }>();

const { t } = useI18n();
const charity = useCharity();
const open = ref(false);

const visible = computed(() => canViewRecordHistory(props.rootModel, (codename) => charity.hasPermission(codename)));
</script>

<template>
  <template v-if="visible">
    <UiButton variant="outline" size="sm" aria-haspopup="dialog" data-testid="history-button" @click="open = true">
      <History class="size-4" aria-hidden="true" /> {{ label ?? t("history.button") }}
    </UiButton>
    <HistoryDrawer
      :open="open"
      :root-model="rootModel"
      :root-id="rootId"
      :title="title"
      @close="open = false"
      @reverted="emit('reverted')"
    />
  </template>
</template>
