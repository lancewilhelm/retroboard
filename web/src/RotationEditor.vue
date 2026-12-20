<script setup>
// The apps that the board goes through, and how long each one stays.
import { computed, ref } from "vue";
import { actions, board } from "./board.js";

const error = ref("");
const titles = computed(() => Object.fromEntries(board.value.apps.map((app) => [app.id, app.title])));

async function attempt(action) {
  try {
    await action();
    error.value = "";
  } catch (problem) {
    error.value = problem.message;
  }
}
function change(edit) {
  const items = board.value.rotation.map((item) => ({ ...item }));
  edit(items);
  return attempt(() => actions.setRotation(items));
}
const add = (event) => {
  const app = event.target.value;
  event.target.value = "";
  change((items) => items.push({ app, seconds: 15 }));
};
const move = (index, by) => change((items) => items.splice(index + by, 0, ...items.splice(index, 1)));
const remove = (index) => change((items) => items.splice(index, 1));
const setSeconds = (index, event) => change((items) => (items[index].seconds = event.target.valueAsNumber));
</script>

<template>
  <section class="card" aria-labelledby="rotation-title">
    <header class="row">
      <h2 id="rotation-title">Rotation</h2>
      <button type="button" :class="{ primary: board.mode !== 'rotation' }" :disabled="!board.rotation.length" @click="attempt(actions.rotate)">
        {{ board.mode === "rotation" ? "Start again" : "Start rotation" }}
      </button>
    </header>
    <p v-if="!board.rotation.length" class="note">Add the apps that the board should go through.</p>
    <ol>
      <li v-for="(item, index) in board.rotation" :key="index">
        <span class="name">{{ titles[item.app] || `${item.app} (missing)` }}</span>
        <label><input type="number" min="3" max="3600" :value="item.seconds" :aria-label="`Seconds for ${titles[item.app] || item.app}`" @change="setSeconds(index, $event)" /> s</label>
        <button type="button" class="icon" :disabled="index === 0" :aria-label="`Move ${titles[item.app] || item.app} up`" @click="move(index, -1)">↑</button>
        <button type="button" class="icon" :disabled="index === board.rotation.length - 1" :aria-label="`Move ${titles[item.app] || item.app} down`" @click="move(index, 1)">↓</button>
        <button type="button" class="icon" :aria-label="`Remove ${titles[item.app] || item.app}`" @click="remove(index)">×</button>
      </li>
    </ol>
    <select aria-label="Add an app to the rotation" @change="add">
      <option value="">Add an app…</option>
      <option v-for="app in board.apps" :key="app.id" :value="app.id">{{ app.title }}</option>
    </select>
    <p v-if="error" class="note error" role="alert">{{ error }}</p>
  </section>
</template>

<style scoped>
ol { list-style: none; margin: 0 0 12px; padding: 0; }
li { display: flex; align-items: center; gap: 6px; padding: 6px 0; border-top: 1px solid var(--line); }
.name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; }
label { color: var(--muted); margin-right: 4px; white-space: nowrap; }
input { width: 4.6rem; }
</style>
