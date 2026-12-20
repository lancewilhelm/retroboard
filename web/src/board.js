// The connection to the board: its description, its frames, and the requests that change it.
import { ref, shallowRef } from "vue";

export const board = ref(null); // The answer of /api/board
export const frame = shallowRef(null); // The RGB bytes of the current frame
export const online = ref(true);

const HEADER = 5; // One byte of brightness and four of revision, as in board.py
const SILENCE = 15000; // The server repeats the last frame every 5 seconds

let revision = null;

async function request(method, path, body) {
  const options = { method };
  if (body) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options).catch(() => {
    throw new Error("The board cannot be reached.");
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw Object.assign(new Error(data.error || "The board did not accept this."), { setting: data.setting });
  board.value = data;
}

export const actions = {
  show: (app) => request("POST", "/api/show", { app }),
  turnOff: () => request("POST", "/api/off", {}),
  rotate: () => request("POST", "/api/rotate", {}),
  setRotation: (items) => request("PUT", "/api/rotation", { items }),
  setBrightness: (value) => request("PUT", "/api/brightness", { value }),
  configure: (app, changes) => request("PATCH", `/api/apps/${app}/settings`, changes),
};

async function readFrames(signal, heard) {
  const response = await fetch("/api/frames", { signal });
  if (!response.ok) throw new Error();
  const [width, height] = response.headers.get("X-Board-Size").split("x").map(Number);
  const length = HEADER + width * height * 3;
  const reader = response.body.getReader();
  let rest = new Uint8Array(0);
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    heard();
    const bytes = new Uint8Array(rest.length + value.length);
    bytes.set(rest);
    bytes.set(value, rest.length);
    const complete = Math.floor(bytes.length / length) * length;
    rest = bytes.slice(complete);
    if (!complete) continue;
    const packet = bytes.subarray(complete - length, complete); // Skip to the newest frame.
    const latest = new DataView(packet.buffer, packet.byteOffset).getUint32(1);
    if (latest !== revision) {
      await request("GET", "/api/board");
      revision = latest;
    }
    online.value = true;
    frame.value = packet.subarray(HEADER);
  }
}

const visible = () =>
  new Promise((resolve) => {
    if (!document.hidden) return resolve();
    document.addEventListener("visibilitychange", resolve, { once: true });
  });

export async function connect() {
  for (;;) {
    await visible(); // A hidden page does not need frames.
    const stop = new AbortController();
    let silence;
    const heard = () => {
      clearTimeout(silence);
      silence = setTimeout(() => stop.abort(), SILENCE);
    };
    const hide = () => document.hidden && stop.abort();
    document.addEventListener("visibilitychange", hide);
    heard();
    try {
      await readFrames(stop.signal, heard);
    } catch {
      // Reported below, and tried again.
    }
    clearTimeout(silence);
    stop.abort();
    document.removeEventListener("visibilitychange", hide);
    revision = null;
    if (document.hidden) continue;
    online.value = false;
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
}
