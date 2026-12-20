<script setup>
import { computed, ref } from "vue";
import { actions, board, online } from "./board.js";
import LedPanel from "./LedPanel.vue";
import RotationEditor from "./RotationEditor.vue";
import SettingField from "./SettingField.vue";

const chosen = ref(null); // The app whose settings are open. It follows the board until you choose one.
const error = ref("");
const app = computed(() => {
  const find = (id) => board.value.apps.find((app) => app.id === id);
  return find(chosen.value) || find(board.value.showing) || board.value.apps[0];
});
const status = computed(() => {
  if (board.value.mode === "off") return "The board is off";
  const title = board.value.apps.find((app) => app.id === board.value.showing)?.title;
  if (!title) return "Nothing to show";
  return board.value.mode === "rotation" ? `${title}, in rotation` : title;
});

async function attempt(action) {
  try {
    await action();
    error.value = "";
  } catch (problem) {
    error.value = problem.message;
  }
}
</script>

<template>
  <main>
    <header class="top">
      <h1>RetroBoard</h1>
      <p v-if="!online" class="offline" role="status">Not connected. Trying again…</p>
      <p v-else-if="board" class="status">{{ status }}</p>
    </header>
    <LedPanel :class="{ stale: !online }" />
    <template v-if="board">
      <div class="controls">
        <label class="brightness">
          Brightness
          <input type="range" min="1" max="100" :value="board.brightness" @change="attempt(() => actions.setBrightness($event.target.valueAsNumber))" />
          <output>{{ board.brightness }}%</output>
        </label>
        <button type="button" :disabled="board.mode === 'off'" @click="attempt(actions.turnOff)">Turn off</button>
      </div>
      <p v-if="error" class="note error" role="alert">{{ error }}</p>
      <div class="columns">
        <div class="side">
          <nav class="card" aria-label="Apps">
            <h2>Apps</h2>
            <button v-for="item in board.apps" :key="item.id" type="button" class="app" :aria-current="item.id === app?.id" @click="chosen = item.id">
              <span>{{ item.title }}</span>
              <span v-if="item.error" class="tag error">Problem</span>
              <span v-else-if="item.id === board.showing && board.mode !== 'off'" class="tag live">On board</span>
            </button>
          </nav>
          <section v-if="board.broken.length" class="card" aria-label="Files that cannot be loaded">
            <h2>Cannot be loaded</h2>
            <p v-for="file in board.broken" :key="file.id" class="note error"><strong>{{ file.id }}</strong><br />{{ file.error }}</p>
          </section>
          <RotationEditor />
        </div>
        <section v-if="app" class="card settings" :aria-label="`${app.title} settings`">
          <header class="row">
            <h2>{{ app.title }}</h2>
            <button type="button" class="primary" :disabled="board.mode === 'app' && board.showing === app.id" @click="attempt(() => actions.show(app.id))">Show on board</button>
          </header>
          <p class="note description">{{ app.description }}</p>
          <p v-if="app.error" class="note error" role="status">{{ app.error }}</p>
          <SettingField v-for="setting in app.settings" :key="`${app.id}-${setting.name}`" :app="app.id" :setting="setting" />
          <p v-if="!app.settings.length" class="note">This app has no settings.</p>
        </section>
      </div>
    </template>
  </main>
</template>

<style scoped>
main { max-width: 880px; margin: 0 auto; padding: 20px 16px 48px; }
.top { display: flex; align-items: baseline; justify-content: space-between; gap: 16px; margin-bottom: 12px; }
.status { color: var(--muted); }
.offline { color: var(--bad); }
.stale { opacity: .45; }
.controls { display: flex; align-items: center; justify-content: space-between; gap: 20px; margin: 14px 0 18px; }
.brightness { display: flex; align-items: center; gap: 12px; flex: 1; min-width: 0; max-width: 480px; }
.brightness input { flex: 1; width: 0; min-width: 60px; }
output { width: 3rem; color: var(--muted); font-variant-numeric: tabular-nums; }
.columns { display: grid; grid-template-columns: 360px 1fr; gap: 16px; align-items: start; }
.app { display: flex; justify-content: space-between; align-items: center; width: 100%; padding: 10px; border-color: transparent; background: none; text-align: left; }
.app[aria-current="true"] { background: var(--raised); }
.tag { font-size: 12px; }
.live { color: var(--accent); }
.description { margin-bottom: 14px; }
@media (max-width: 720px) {
  /* One column: the settings come right after the list of apps. */
  .columns { display: flex; flex-direction: column; align-items: stretch; gap: 0; }
  .side { display: contents; }
  .columns > *, .side > * { order: 2; }
  .side > nav { order: 0; }
  .settings { order: 1 !important; }
}
</style>
