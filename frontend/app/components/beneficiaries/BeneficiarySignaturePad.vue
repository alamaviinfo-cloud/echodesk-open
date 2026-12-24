<script setup lang="ts">
import { onBeforeUnmount, useId } from "vue";
import { Eraser, PenLine, Undo2, Upload } from "lucide-vue-next";

defineProps<{
  /** Inline validation message, e.g. "Please collect a signature". */
  error?: string;
  /** Grow the drawing area to fill a full-height parent (full-screen signing on phones). */
  fill?: boolean;
}>();

/** Fired whenever the captured signature changes (stroke, undo, clear, file). */
const emit = defineEmits<{ change: [] }>();

const { t } = useI18n();
const mode = ref<"draw" | "upload">("draw");
const canvasRef = ref<HTMLCanvasElement | null>(null);
const uploadedFile = ref<File | null>(null);
const strokeCount = ref(0);
const fileInputId = useId();
const errorId = useId();

interface Point {
  x: number;
  y: number;
}
/** Strokes keep the box size they were drawn in, so a resize can redraw them proportionally. */
interface Stroke {
  width: number;
  height: number;
  points: Point[];
}

let strokes: Stroke[] = [];
let current: Stroke | null = null;
let ctx: CanvasRenderingContext2D | null = null;
let observer: ResizeObserver | null = null;

function boxSize() {
  const c = canvasRef.value;
  return { width: c?.clientWidth ?? 0, height: c?.clientHeight ?? 0 };
}

/**
 * Matches the backing store to the displayed size (crisp on high-DPI screens)
 * and redraws. Runs on mount and whenever the box changes, e.g. when a phone
 * rotates — otherwise the old bitmap is stretched and new strokes land offset.
 */
function resize() {
  const c = canvasRef.value;
  const { width, height } = boxSize();
  if (!c || !width || !height) return;
  const ratio = window.devicePixelRatio || 1;
  c.width = Math.round(width * ratio);
  c.height = Math.round(height * ratio);
  ctx = c.getContext("2d");
  if (!ctx) return;
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.lineWidth = 2.5;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.strokeStyle = "#0f172a";
  redraw();
}

function redraw() {
  if (!ctx) return;
  const { width, height } = boxSize();
  ctx.clearRect(0, 0, width, height);
  for (const stroke of strokes) drawStroke(stroke, Math.min(width / stroke.width, height / stroke.height));
}

function drawStroke(stroke: Stroke, scale: number) {
  if (!ctx || !stroke.points.length) return;
  const [first, ...rest] = stroke.points;
  ctx.beginPath();
  ctx.moveTo(first!.x * scale, first!.y * scale);
  // A single tap still leaves a visible dot thanks to the round line cap.
  if (!rest.length) ctx.lineTo(first!.x * scale + 0.01, first!.y * scale);
  for (const p of rest) ctx.lineTo(p.x * scale, p.y * scale);
  ctx.stroke();
}

function point(e: PointerEvent): Point {
  const r = canvasRef.value!.getBoundingClientRect();
  return { x: e.clientX - r.left, y: e.clientY - r.top };
}

function start(e: PointerEvent) {
  if (!ctx) resize();
  if (!ctx) return;
  const { width, height } = boxSize();
  current = { width, height, points: [point(e)] };
  (e.target as HTMLElement).setPointerCapture?.(e.pointerId);
}

function move(e: PointerEvent) {
  if (!current || !ctx) return;
  const prev = current.points[current.points.length - 1]!;
  const p = point(e);
  current.points.push(p);
  ctx.beginPath();
  ctx.moveTo(prev.x, prev.y);
  ctx.lineTo(p.x, p.y);
  ctx.stroke();
}

function end() {
  if (!current) return;
  strokes.push(current);
  if (current.points.length === 1) drawStroke(current, 1);
  current = null;
  strokeCount.value = strokes.length;
  emit("change");
}

function undo() {
  strokes.pop();
  strokeCount.value = strokes.length;
  redraw();
  emit("change");
}

function clear() {
  strokes = [];
  current = null;
  strokeCount.value = 0;
  redraw();
  emit("change");
}

function onFile(e: Event) {
  uploadedFile.value = (e.target as HTMLInputElement).files?.[0] ?? null;
  emit("change");
}

function isEmpty(): boolean {
  return mode.value === "upload" ? !uploadedFile.value : strokes.length === 0;
}

/** Returns the signature as a Blob (drawn PNG or uploaded file), or null if nothing was captured. */
async function getSignature(): Promise<Blob | null> {
  if (mode.value === "upload") return uploadedFile.value;
  const c = canvasRef.value;
  if (!strokes.length || !c) return null;
  return new Promise((resolve) => c.toBlob((b) => resolve(b), "image/png"));
}

onMounted(() => {
  resize();
  if (typeof ResizeObserver !== "undefined" && canvasRef.value) {
    observer = new ResizeObserver(() => resize());
    observer.observe(canvasRef.value);
  }
});

onBeforeUnmount(() => observer?.disconnect());

defineExpose({ getSignature, clear, isEmpty });
</script>

<template>
  <!-- data-no-ptr: strokes must never start the app shell's pull-to-refresh. -->
  <div data-no-ptr :class="fill ? 'flex h-full min-h-0 flex-col' : undefined">
    <div class="mb-2 inline-flex self-start rounded-lg border border-slate-200 p-0.5" role="group" :aria-label="t('beneficiaries.signature')">
      <button
        type="button"
        :aria-pressed="mode === 'draw'"
        :class="['inline-flex h-9 items-center gap-1.5 rounded-md px-3 text-sm', mode === 'draw' ? 'bg-primary-100 text-primary-700' : 'text-slate-600']"
        @click="mode = 'draw'; emit('change')"
      >
        <PenLine class="size-3.5" aria-hidden="true" /> {{ t("beneficiaries.signDraw") }}
      </button>
      <button
        type="button"
        :aria-pressed="mode === 'upload'"
        :class="['inline-flex h-9 items-center gap-1.5 rounded-md px-3 text-sm', mode === 'upload' ? 'bg-primary-100 text-primary-700' : 'text-slate-600']"
        @click="mode = 'upload'; emit('change')"
      >
        <Upload class="size-3.5" aria-hidden="true" /> {{ t("beneficiaries.signUpload") }}
      </button>
    </div>

    <div v-show="mode === 'draw'" :class="fill ? 'flex min-h-0 flex-1 flex-col' : undefined">
      <div class="theme-paper relative rounded-lg" :class="fill ? 'min-h-0 flex-1' : undefined">
        <canvas
          ref="canvasRef"
          role="img"
          :aria-label="t('beneficiaries.signatureCanvasLabel')"
          :aria-describedby="error ? errorId : undefined"
          class="block w-full cursor-crosshair touch-none rounded-lg border bg-logo-surface"
          :class="[fill ? 'h-full min-h-28' : 'h-56 sm:h-44', error ? 'border-red-400' : 'border-slate-300']"
          data-testid="signature-canvas"
          @pointerdown="start"
          @pointermove="move"
          @pointerup="end"
          @pointercancel="end"
          @pointerleave="end"
        />
        <!-- "Sign here" guide: drawn in CSS so it never ends up in the exported image. -->
        <div class="pointer-events-none absolute inset-x-6 bottom-10 border-b border-dashed border-slate-300" aria-hidden="true">
          <span class="absolute -top-5 left-0 text-xs text-slate-500">✕ {{ t("beneficiaries.signHere") }}</span>
        </div>
      </div>
      <div class="mt-2 flex flex-wrap gap-2">
        <UiButton type="button" variant="outline" size="sm" :disabled="strokeCount === 0" data-testid="signature-undo" @click="undo">
          <Undo2 class="size-4" /> {{ t("beneficiaries.signUndo") }}
        </UiButton>
        <UiButton type="button" variant="outline" size="sm" :disabled="strokeCount === 0" data-testid="signature-clear" @click="clear">
          <Eraser class="size-4" /> {{ t("beneficiaries.signClear") }}
        </UiButton>
      </div>
    </div>

    <div v-show="mode === 'upload'" class="rounded-lg border border-dashed p-4" :class="error ? 'border-red-400' : 'border-slate-300'">
      <label :for="fileInputId" class="mb-1 block text-sm font-medium">{{ t("beneficiaries.signUploadLabel") }}</label>
      <input :id="fileInputId" type="file" accept="image/*,.pdf" class="block w-full text-sm" @change="onFile" />
      <p v-if="uploadedFile" class="mt-1 text-xs text-muted-foreground">{{ uploadedFile.name }}</p>
    </div>

    <p v-if="error" :id="errorId" class="mt-1.5 text-xs font-medium text-destructive" role="alert">{{ error }}</p>
  </div>
</template>
