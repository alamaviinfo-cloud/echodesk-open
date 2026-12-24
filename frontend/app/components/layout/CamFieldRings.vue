<script setup lang="ts">
/**
 * The moving ring of the light field ("The echo in the field"). The eleven
 * still rings are the field's own background (`.cam-field--rings`, cam.css); this is the one ring that leaves the
 * brand mark when something was saved (`camFieldEcho`, sent by every `camEcho`). Decoration only: hidden from
 * assistive technology, never clickable, under everything that follows it in the shell, not printed, and not drawn
 * where the glass design is off (`?embed=1`).
 */
const cam = useCamLayer();
</script>

<template>
  <div v-if="cam" class="cam-field-rings" aria-hidden="true" data-testid="cam-field-rings">
    <span class="cam-field-echo" />
  </div>
</template>
