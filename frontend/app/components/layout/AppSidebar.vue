<script setup lang="ts">
import { cn } from "~/utils/cn";
import { useBrand } from "~/composables/useBrand";

defineProps<{ class?: string }>();
const emit = defineEmits<{ navigate: [] }>();

const { t } = useI18n();
const charity = useCharity();

const brand = useBrand();
const charityName = computed(() => charity.current.value?.name || brand.name.value);
</script>

<template>
  <aside :class="cn('flex flex-col', $props.class)" :aria-label="t('nav.label')">
    <!-- Charity brand -->
    <div class="flex items-center gap-3 px-5 pb-5 pt-5">
      <img
        v-if="charity.current.value?.logo"
        :src="charity.current.value.logo"
        alt=""
        class="size-10 shrink-0 rounded-xl bg-logo-surface object-contain p-0.5 shadow-sm ring-1 ring-border"
        data-testid="sidebar-logo"
      />
      <div
        v-else
        class="grid size-10 shrink-0 place-items-center rounded-xl bg-primary-600 text-lg font-bold text-white shadow-sm"
        aria-hidden="true"
      >
        {{ charityName.charAt(0).toLocaleUpperCase() }}
      </div>
      <p class="min-w-0 text-[15px] font-semibold leading-tight tracking-tight text-foreground line-clamp-2" :title="charityName">
        {{ charityName }}
      </p>
    </div>

    <AppMenu @navigate="emit('navigate')" />
  </aside>
</template>
