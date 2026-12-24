<script setup lang="ts">
// The fixed choices of a standard question (gender, availability…): the organization may leave some out ("other",
// say). The server keeps the ticked ones in the catalog's order and labels them in every language; one stays ticked.
const props = defineProps<{ mapsTo: string; choices: string[] }>();
const options = defineModel<string[]>({ required: true });

const { t } = useI18n();

function toggle(choice: string, on: boolean) {
  const picked = new Set(options.value);
  if (on) picked.add(choice);
  else picked.delete(choice);
  options.value = props.choices.filter((c) => picked.has(c));
}
</script>

<template>
  <fieldset class="space-y-v2-4" data-testid="choice-subset">
    <legend class="text-v2-body-sm font-v2-strong">{{ t("applications.builder.fixedChoices") }}</legend>
    <p class="text-v2-caption text-v2-muted">{{ t("applications.builder.fixedChoicesHint") }}</p>
    <div class="flex flex-wrap gap-x-5 gap-y-1">
      <label v-for="choice in choices" :key="choice" class="inline-flex min-h-11 items-center gap-2 text-v2-body-sm sm:min-h-0">
        <input
          type="checkbox"
          class="size-4"
          :checked="options.includes(choice)"
          :disabled="options.length === 1 && options.includes(choice)"
          :data-testid="`choice-${choice}`"
          @change="toggle(choice, ($event.target as HTMLInputElement).checked)"
        />
        {{ t(`applications.choices.${mapsTo}.${choice}`) }}
      </label>
    </div>
  </fieldset>
</template>
