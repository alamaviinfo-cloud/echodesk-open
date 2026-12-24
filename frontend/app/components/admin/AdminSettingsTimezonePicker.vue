<script setup lang="ts">
import { computed, nextTick, ref, useId, watch } from "vue";
import { ChevronDown } from "lucide-vue-next";
import { filterTimezones, timezoneOptions } from "~/utils/organizationForm";

/**
 * Settings → Organization details: the time zone as a searchable list (about 400 zones), Europe/Istanbul first.
 * Typing filters it; ↑/↓ move, Enter picks, Esc puts the saved zone back. Inside `UiFormField` the input gets the label.
 */
defineProps<{ disabled?: boolean }>();
const zone = defineModel<string>({ required: true });
const { t } = useI18n();

const text = ref(zone.value);
const open = ref(false);
const active = ref(0);
const listId = useId();
const optionPrefix = useId();

watch(zone, (value) => {
  if (!open.value) text.value = value;
});

// The full list until the person types something other than the zone already shown.
const query = computed(() => (text.value === zone.value ? "" : text.value));
const options = computed(() => filterTimezones(timezoneOptions(zone.value), query.value));
const optionId = (index: number) => `${optionPrefix}-${index}`;
const activeDescendant = computed(() => (open.value && options.value.length ? optionId(active.value) : undefined));

function show() {
  if (open.value) return;
  open.value = true;
  active.value = Math.max(0, options.value.indexOf(zone.value));
}

function close() {
  open.value = false;
  text.value = zone.value;
}

function pick(value: string | undefined) {
  if (!value) return;
  zone.value = value;
  close();
}

function move(delta: number) {
  const count = options.value.length;
  if (!open.value) return show();
  if (!count) return;
  active.value = (active.value + delta + count) % count;
  void nextTick(() => document.getElementById(optionId(active.value))?.scrollIntoView?.({ block: "nearest" }));
}

function onInput() {
  show();
  active.value = 0;
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === "ArrowDown") move(1);
  else if (event.key === "ArrowUp") move(-1);
  else if (event.key === "Enter" && open.value) pick(options.value[active.value]);
  else if (event.key === "Escape" && open.value) close();
  else return;
  event.preventDefault();
}
</script>

<template>
  <div class="relative" data-testid="settings-timezone">
    <UiInput
      v-model="text"
      role="combobox"
      autocomplete="off"
      aria-autocomplete="list"
      :aria-expanded="open"
      :aria-controls="listId"
      :aria-activedescendant="activeDescendant"
      :disabled="disabled"
      :placeholder="t('settings.identity.timezoneSearch')"
      class="pe-9"
      data-testid="settings-timezone-input"
      @focus="show"
      @click="show"
      @update:model-value="onInput"
      @keydown="onKeydown"
      @blur="close"
    />
    <ChevronDown class="pointer-events-none absolute end-2.5 top-1/2 size-4 -translate-y-1/2 text-v2-muted" aria-hidden="true" />
    <ul
      v-show="open"
      :id="listId"
      role="listbox"
      :aria-label="t('settings.identity.timezone')"
      class="absolute inset-x-0 z-30 mt-v2-4 max-h-64 overflow-y-auto rounded-v2-md border border-v2-border bg-v2-surface p-v2-4 shadow-v2-overlay"
      data-testid="settings-timezone-list"
    >
      <li
        v-for="(option, index) in options"
        :id="optionId(index)"
        :key="option"
        role="option"
        :aria-selected="option === zone"
        class="cursor-pointer truncate rounded-v2-sm px-v2-8 py-v2-4 text-v2-body-sm [@media(pointer:coarse)]:py-v2-8"
        :class="[index === active ? 'bg-v2-subtle' : '', option === zone ? 'font-v2-strong text-v2-strong' : 'text-v2-text']"
        data-testid="settings-timezone-option"
        @mousemove="active = index"
        @mousedown.prevent
        @click="pick(option)"
      >
        {{ option }}
      </li>
      <li v-if="!options.length" role="presentation" class="px-v2-8 py-v2-8 text-v2-body-sm text-v2-muted" data-testid="settings-timezone-empty">
        {{ t("common.noResults") }}
      </li>
    </ul>
  </div>
</template>
