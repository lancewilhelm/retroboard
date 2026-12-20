<script setup>
// Draws the frame as a panel of round LEDs, seen straight on. From the retroboard-flight project.
import { onMounted, onUnmounted, useTemplateRef, watch } from "vue";
import { board, frame } from "./board.js";

const holder = useTemplateRef("holder");
const canvas = useTemplateRef("canvas");
const unlit = document.createElement("canvas"); // The panel without light, drawn once for each size
let waiting = 0;
let resizing;

function dot(context, x, y, size, offset, start, stops) {
  const fill = context.createRadialGradient(x - offset, y - offset, start, x, y, size);
  for (const [at, color] of stops) fill.addColorStop(at, color);
  context.fillStyle = fill;
  context.beginPath();
  context.arc(x, y, size, 0, 2 * Math.PI);
  context.fill();
}

function prepare(columns, rows) {
  const scale = window.devicePixelRatio || 1;
  // A whole number of device pixels per LED keeps every dot identical.
  const step = Math.max(3, Math.floor((holder.value.clientWidth * scale) / columns));
  const width = step * columns;
  const height = step * rows;
  if (canvas.value.width !== width || canvas.value.height !== height) {
    canvas.value.width = unlit.width = width;
    canvas.value.height = unlit.height = height;
    canvas.value.style.width = `${width / scale}px`;
    const context = unlit.getContext("2d");
    for (let y = 0; y < rows; y++)
      for (let x = 0; x < columns; x++)
        dot(context, (x + 0.5) * step, (y + 0.5) * step, step * 0.4, step * 0.12, 0, [[0, "#303438"], [1, "#16191b"]]);
  }
  return step;
}

function draw() {
  waiting = 0;
  if (!frame.value || !board.value || !canvas.value) return;
  const { width: columns, height: rows } = board.value;
  const step = prepare(columns, rows);
  const radius = step * 0.4;
  const context = canvas.value.getContext("2d");
  context.clearRect(0, 0, canvas.value.width, canvas.value.height);
  context.drawImage(unlit, 0, 0);
  const lit = [];
  for (let i = 0; i < columns * rows; i++) {
    const [r, g, b] = frame.value.subarray(i * 3, i * 3 + 3);
    if (r + g + b) lit.push({ x: ((i % columns) + 0.5) * step, y: (Math.floor(i / columns) + 0.5) * step, r, g, b });
  }
  context.globalCompositeOperation = "lighter";
  for (const { x, y, r, g, b } of lit)
    dot(context, x, y, step * 1.15, 0, radius * 0.6, [[0, `rgba(${r},${g},${b},.16)`], [1, `rgba(${r},${g},${b},0)`]]);
  context.globalCompositeOperation = "source-over";
  for (const { x, y, r, g, b } of lit) {
    const white = (0.7 * Math.max(r, g, b)) / 255;
    const center = [r, g, b].map((value) => Math.round(value + (255 - value) * white));
    const edge = [r, g, b].map((value) => Math.round(value * 0.85));
    dot(context, x, y, radius * 1.05, 0, 0, [[0, `rgb(${center})`], [0.6, `rgb(${r},${g},${b})`], [1, `rgb(${edge})`]]);
  }
}

const schedule = () => (waiting ||= requestAnimationFrame(draw));

watch(frame, schedule);
onMounted(() => {
  resizing = new ResizeObserver(schedule);
  resizing.observe(holder.value);
});
onUnmounted(() => resizing.disconnect());
</script>

<template>
  <div class="panel">
    <div ref="holder" class="holder">
      <canvas ref="canvas" role="img" :aria-label="`Live picture of the LED board${board?.showing ? `, showing ${board.showing}` : ''}`" />
    </div>
  </div>
</template>

<style scoped>
.panel { padding: clamp(6px, 1.4vw, 14px); border-radius: 10px; background: #050607; border: 1px solid var(--line); }
.holder { aspect-ratio: 2; display: flex; justify-content: center; align-items: center; overflow: hidden; }
canvas { display: block; }
</style>
