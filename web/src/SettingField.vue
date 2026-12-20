<script setup>
// One form field for a setting that an app declares. It saves while you type.
import { ref, watch } from "vue";
import { actions } from "./board.js";

const props = defineProps({ app: { type: String, required: true }, setting: { type: Object, required: true } });
const id = `${props.app}-${props.setting.name}`;
const draft = ref(props.setting.value);
const error = ref("");
let editing = false;
let timer;

// Follow changes from another browser, but never replace what is being typed.
watch(() => props.setting.value, (value) => { if (!editing) draft.value = value; });

async function save() {
  clearTimeout(timer);
  timer = undefined;
  try {
    await actions.configure(props.app, { [props.setting.name]: draft.value });
    error.value = "";
  } catch (problem) {
    error.value = problem.message;
  }
}
function edit() {
  editing = true;
  clearTimeout(timer);
  timer = setTimeout(save, 350);
}
async function finish() {
  if (timer) await save();
  editing = false;
  if (!error.value) draft.value = props.setting.value;
}
</script>

<template>
  <div class="field" :class="setting.kind">
    <label :for="id">{{ setting.label }}</label>
    <select v-if="setting.kind === 'choice'" :id="id" v-model="draft" @change="save">
      <option v-for="option in setting.options" :key="option.value" :value="option.value">{{ option.label }}</option>
    </select>
    <input v-else-if="setting.kind === 'toggle'" :id="id" v-model="draft" type="checkbox" @change="save" />
    <input v-else-if="setting.kind === 'color'" :id="id" v-model="draft" type="color" @input="edit" @change="finish" />
    <span v-else-if="setting.kind === 'number'" class="number">
      <input :id="id" v-model.number="draft" type="number" inputmode="decimal" :min="setting.min" :max="setting.max" :step="setting.step"
        :aria-invalid="!!error" :aria-describedby="`${id}-note`" @input="edit" @blur="finish" />
      <span v-if="setting.unit" class="unit">{{ setting.unit }}</span>
    </span>
    <input v-else :id="id" v-model="draft" type="text" :maxlength="setting.max_length" :aria-invalid="!!error"
      :aria-describedby="`${id}-note`" @input="edit" @blur="finish" />
    <p v-if="error || setting.help" :id="`${id}-note`" class="note" :class="{ error }">{{ error || setting.help }}</p>
  </div>
</template>

<style scoped>
.field { display: grid; grid-template-columns: minmax(8rem, 2fr) 3fr; align-items: center; gap: 4px 16px; padding: 10px 0; border-top: 1px solid var(--line); }
.number { display: flex; align-items: center; gap: 10px; }
.number input { width: 6.5rem; }
.unit { color: var(--muted); }
.note { grid-column: 2; }
</style>
