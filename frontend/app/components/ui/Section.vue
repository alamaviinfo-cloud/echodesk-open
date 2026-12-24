<script setup lang="ts">
import { computed, inject, provide, ref, useId } from "vue";
import { FORM_SHELL_SECTION, useFormShellPart } from "~/composables/useFormShell";

/**
 * A titled part of a page or form: heading, optional one-line description and at most one action
 * beside the heading. It draws no card, so a section never ends up as a card inside a card; sections are separated
 * by a rule. It is a group named by its heading; only a `landmark` section becomes a `<section>` region, so a form
 * with many sections does not flood the screen reader's landmark list. Inside a `FormPage` a top-level section is
 * a part of the form's index (its fields count towards it); a section inside a section stays part of its parent.
 */
const props = withDefaults(
  defineProps<{
    title: string;
    description?: string;
    /** Heading level: 2 under the page's `<h1>`, 3 for a section inside a section. */
    level?: 2 | 3;
    /** Draw no rule above the section (the first one on a page). */
    flush?: boolean;
    /** A main part of the page worth a landmark (`<section>` region); default a named group. */
    landmark?: boolean;
  }>(),
  { description: "", level: 2, flush: false, landmark: false },
);

const headingId = useId();
const root = ref<HTMLElement | null>(null);
const parentSection = inject(FORM_SHELL_SECTION, null);
provide(FORM_SHELL_SECTION, parentSection ?? headingId);
if (!parentSection) useFormShellPart((shell) => shell.addSection({ id: headingId, title: () => props.title, el: () => root.value }));
const tag = computed(() => `h${props.level}`);
</script>

<template>
  <component
    :is="landmark ? 'section' : 'div'"
    ref="root"
    :role="landmark ? undefined : 'group'"
    :aria-labelledby="headingId"
    class="scroll-mt-v2-24 space-y-v2-16"
    :class="flush ? '' : 'border-t border-v2-border pt-v2-24 first:border-t-0 first:pt-0'"
    data-testid="ui-section"
  >
    <header class="flex flex-wrap items-start justify-between gap-x-v2-16 gap-y-v2-8">
      <div class="min-w-0 space-y-v2-4">
        <component :is="tag" :id="headingId" class="text-v2-title-sm font-v2-strong text-v2-strong">{{ title }}</component>
        <p v-if="description" class="text-v2-body-sm text-v2-muted" data-testid="ui-section-description">{{ description }}</p>
      </div>
      <div v-if="$slots.action" class="shrink-0" data-testid="ui-section-action"><slot name="action" /></div>
    </header>
    <div class="min-w-0"><slot /></div>
  </component>
</template>
