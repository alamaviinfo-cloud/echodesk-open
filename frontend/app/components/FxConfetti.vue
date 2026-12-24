<script setup lang="ts">
import { useCelebrate } from "~/composables/useCelebrate";

const { bursts } = useCelebrate();

const COLORS = ["#10b981", "#3b82f6", "#f59e0b", "#ef4444", "#8b5cf6", "#06b6d4"];
const PARTICLES = 14;

// Pre-computed angular spread so each particle flies a different direction.
function particleStyle(i: number) {
  const angle = (Math.PI * 2 * i) / PARTICLES + (i % 3) * 0.3;
  const dist = 38 + (i % 5) * 12;
  return {
    "--dx": `${Math.cos(angle) * dist}px`,
    "--dy": `${Math.sin(angle) * dist - 10}px`,
    "--rot": `${(i % 2 ? 1 : -1) * (180 + i * 20)}deg`,
    background: COLORS[i % COLORS.length],
    animationDelay: `${(i % 4) * 12}ms`,
  };
}
</script>

<template>
  <Teleport to="body">
    <div class="pointer-events-none fixed inset-0 z-[100] overflow-hidden" aria-hidden="true">
      <div
        v-for="burst in bursts"
        :key="burst.id"
        class="absolute"
        :style="{ left: `${burst.x}px`, top: `${burst.y}px` }"
      >
        <span class="fx-ring" />
        <span
          v-for="i in PARTICLES"
          :key="i"
          class="fx-particle"
          :style="particleStyle(i - 1)"
        />
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.fx-ring {
  position: absolute;
  left: -6px;
  top: -6px;
  width: 12px;
  height: 12px;
  border-radius: 9999px;
  border: 2px solid #10b981;
  animation: fx-ring 0.5s ease-out forwards;
}
.fx-particle {
  position: absolute;
  left: -3px;
  top: -3px;
  width: 7px;
  height: 7px;
  border-radius: 2px;
  animation: fx-pop 0.8s cubic-bezier(0.2, 0.7, 0.3, 1) forwards;
}
@keyframes fx-ring {
  0% { transform: scale(0.3); opacity: 0.9; }
  100% { transform: scale(3.5); opacity: 0; }
}
@keyframes fx-pop {
  0% { transform: translate(0, 0) rotate(0); opacity: 1; }
  100% { transform: translate(var(--dx), var(--dy)) rotate(var(--rot)); opacity: 0; }
}
/* useCelebrate creates no bursts under prefers-reduced-motion; this is a safety net. */
@media (prefers-reduced-motion: reduce) {
  .fx-ring, .fx-particle { display: none; }
}
</style>
