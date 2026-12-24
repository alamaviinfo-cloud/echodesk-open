<script setup lang="ts">
import { computed } from "vue";
import { Clock } from "lucide-vue-next";
import { deviceZone, gmtLabel, zonesDiffer } from "~/utils/orgTime";

/**
 * Times are shown on the organization's clock (`useFormat`). When this device's clock differs (a laptop set to
 * Nairobi, a coordinator abroad), the header says so once, instead of a zone after every time on the page.
 */
const { t } = useI18n();
const fmt = useFormat();
const device = deviceZone();
const show = computed(() => !!fmt.zone.value && zonesDiffer(fmt.zone.value, device));
const offset = computed(() => (fmt.zone.value ? gmtLabel(fmt.zone.value) : ""));
const full = computed(() =>
  fmt.zone.value ? t("common.orgZone.full", { zone: fmt.zone.value, offset: offset.value, device, deviceOffset: gmtLabel(device) }) : "",
);
</script>

<template>
  <span
    v-if="show"
    class="inline-flex shrink-0 items-center gap-1 rounded-full border border-border px-2 py-0.5 text-xs tabular-nums text-muted-foreground"
    :title="full"
    data-testid="org-zone-chip"
  >
    <Clock class="size-3.5" aria-hidden="true" />
    <span class="hidden sm:inline" aria-hidden="true">{{ t("common.orgZone.short") }}</span>
    <span aria-hidden="true">{{ offset }}</span>
    <span class="sr-only">{{ full }}</span>
  </span>
</template>
