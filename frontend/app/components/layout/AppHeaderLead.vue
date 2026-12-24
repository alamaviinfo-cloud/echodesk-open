<script setup lang="ts">
import { ArrowLeft } from "lucide-vue-next";
import { mobileBackTarget, PAGE_BACK_STATE, type PageBack } from "~/utils/pageBack";
import { useBrand } from "~/composables/useBrand";

/**
 * Phone header, left edge: a back arrow when the page has a parent (record pages,
 * pages with `PageHeader :back-to`), otherwise the organization mark, which opens
 * the menu like the Menu tab.
 */
defineProps<{ navOpen?: boolean }>();
const emit = defineEmits<{ "open-nav": [] }>();

const { t } = useI18n();
const route = useRoute();
const router = useRouter();
const charity = useCharity();
const pageBack = useState<PageBack | null>(PAGE_BACK_STATE, () => null);

const target = computed(() => mobileBackTarget(route.path, pageBack.value?.to));
const brand = useBrand();
const charityName = computed(() => charity.current.value?.name || brand.name.value);

// Real history first, so the list comes back with its filters and scroll.
function goBack() {
  if (typeof window !== "undefined" && window.history.state?.back) router.back();
  else if (target.value) void navigateTo(target.value);
}
</script>

<template>
  <UiIconButton v-if="target" class="-ml-1" :label="pageBack?.label || t('common.back')" data-testid="header-back" @click="goBack">
    <ArrowLeft class="size-5" />
  </UiIconButton>
  <button
    v-else
    type="button"
    class="grid size-11 shrink-0 place-items-center rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    :aria-label="t('common.openMenu')"
    :aria-expanded="navOpen"
    aria-controls="mobile-nav"
    data-testid="header-mark"
    @click="emit('open-nav')"
  >
    <!-- contain, not cover: wide logos must not be cropped to a square. -->
    <img v-if="charity.current.value?.logo" :src="charity.current.value.logo" alt="" class="size-8 rounded-lg bg-logo-surface object-contain" />
    <span v-else class="grid size-8 place-items-center rounded-lg bg-primary-600 text-sm font-bold text-white" aria-hidden="true">
      {{ charityName.charAt(0).toLocaleUpperCase() }}
    </span>
  </button>
</template>
