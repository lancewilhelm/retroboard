// The design editor: place text, icons, photos, and shapes on the panel, then send the design as a note.
// The server draws every preview, so the picture here is exactly what the panel will show.
(async () => {
  const { refresh, HEADERS, COLORS, BLANK } = window.loveNote;
  const $ = (id) => document.getElementById(id);
  const KEY = "lovenote-design";
  const options = await (await fetch("api/design/options")).json();
  const W = options.width, H = options.height;
  const DEFAULTS = {
    text: () => ({ type: "text", text: "Hello", font: "6x10", color: "#ff80b0", x: 2, y: 2, scroll: 0 }),
    icon: () => ({ type: "icon", icon: "heart", color: "#ff2850", size: 1, x: 2, y: 2 }),
    line: () => ({ type: "line", color: "#ffffff", x: 0, y: 16, x2: W - 1, y2: 16 }),
    rect: () => ({ type: "rect", color: "#40e0ff", filled: true, x: 8, y: 8, w: 16, h: 16 }),
    border: () => ({ type: "rect", color: "#ff80b0", filled: false, x: 0, y: 0, w: W, h: H }),
  };
  const NAMES = { text: "Text", icon: "Icon", photo: "Photo", line: "Line", rect: "Box" };

  let design = load(), selected = design.items.length ? design.items.length - 1 : -1, boxes = [];
  let inFlight = false, queued = null, sequence = 0, drag = null;
  const HINT = '<div class="hint">Add text, an icon, a photo or a shape below.<br>Drag things on the panel to move them.</div>';
  $("frame").innerHTML = `<div class="led"></div><div class="boxes"></div>${HINT}`;
  const stageLed = new Led.Panel($("frame").querySelector(".led"), "Preview of the design");
  stageLed.show(BLANK);

  function load() {
    try {
      const kept = JSON.parse(localStorage.getItem(KEY));
      if (kept && Array.isArray(kept.items)) return kept;
    } catch { /* Start empty. */ }
    return { items: [] };
  }
  const keep = () => localStorage.setItem(KEY, JSON.stringify(design));
  const item = () => design.items[selected];
  const clamp = (value, low, high) => Math.max(low, Math.min(high, value));

  // Previews: one request at a time, and only the newest result is shown.
  function preview(still = false) {
    keep();
    if (!design.items.length) { showEmpty(); return; }
    const request = { still };
    if (inFlight) { queued = !queued || queued.still ? request : queued; return; }
    run(request);
  }
  async function run(request) {
    inFlight = true;
    const mine = ++sequence;
    try {
      const response = await fetch("api/design/preview", {
        method: "POST", headers: { ...HEADERS, "Content-Type": "application/json" },
        body: JSON.stringify({ design, still: request.still }),
      });
      if (mine !== sequence) return;
      if (!response.ok) { note((await response.json()).error, "error"); return; }
      boxes = JSON.parse(response.headers.get("X-Boxes") || "[]");
      const picture = Led.parse(await response.arrayBuffer());
      if (mine !== sequence) return;
      stageLed.show(picture);
      $("frame").querySelector(".hint")?.remove();
      const dropped = decodeURIComponent(response.headers.get("X-Dropped") || "");
      note(dropped ? `The panel cannot show ${dropped}, so it is left out.` : "", "small");
      paint();
    } catch (error) {
      note(`The preview did not load: ${error.message}`, "error");
    } finally {
      inFlight = false;
      if (queued) { const next = queued; queued = null; run(next); }
    }
  }
  function note(text, kind) { $("design-note").hidden = !text; $("design-note").className = kind; $("design-note").textContent = text; }

  function showEmpty() {
    boxes = [];
    stageLed.show(BLANK);
    $("frame").querySelector(".boxes").innerHTML = "";
    if (!$("frame").querySelector(".hint")) $("frame").insertAdjacentHTML("beforeend", HINT);
    note("", "small");
    renderControls();
  }

  function paint() {
    const frame = $("frame").querySelector(".boxes");
    frame.innerHTML = "";
    boxes.forEach((box, index) => {
      const outline = document.createElement("div");
      outline.className = "box" + (index === selected ? " on" : "");
      Object.assign(outline.style, {
        left: `${(box[0] / W) * 100}%`, top: `${(box[1] / H) * 100}%`,
        width: `${(Math.max(1, box[2]) / W) * 100}%`, height: `${(Math.max(1, box[3]) / H) * 100}%`,
      });
      frame.append(outline);
    });
  }

  // Dragging on the panel moves the item under the finger, or the selected one if it is under the finger too.
  function ledAt(event) {
    const rect = $("frame").getBoundingClientRect();
    return { x: ((event.clientX - rect.left) / rect.width) * W, y: ((event.clientY - rect.top) / rect.height) * H };
  }
  const inside = (box, point) => box && point.x >= box[0] - 1 && point.x <= box[0] + box[2] + 1 && point.y >= box[1] - 1 && point.y <= box[1] + box[3] + 1;
  $("stage").addEventListener("pointerdown", (event) => {
    if (!design.items.length) return;
    const point = ledAt(event);
    let index = inside(boxes[selected], point) ? selected : -1;
    for (let i = boxes.length - 1; index < 0 && i >= 0; i--) if (inside(boxes[i], point)) index = i;
    if (index < 0) return;
    if (index !== selected) { selected = index; renderControls(); paint(); }
    const it = item();
    drag = { start: point, x: it.x, y: it.y, x2: it.x2, y2: it.y2, moved: false };
    $("stage").setPointerCapture(event.pointerId);
    event.preventDefault();
  });
  $("stage").addEventListener("pointermove", (event) => {
    if (!drag) return;
    const point = ledAt(event), it = item();
    const dx = Math.round(point.x - drag.start.x), dy = Math.round(point.y - drag.start.y);
    if (!dx && !dy && !drag.moved) return;
    drag.moved = true;
    move(it, drag.x + dx - it.x, drag.y + dy - it.y);
    preview(true);
  });
  const endDrag = () => { if (drag && drag.moved) { preview(); renderControls(); } drag = null; };
  $("stage").addEventListener("pointerup", endDrag);
  $("stage").addEventListener("pointercancel", endDrag);

  function move(it, dx, dy) {
    it.x = clamp(it.x + dx, -W, 2 * W); it.y = clamp(it.y + dy, -H, 2 * H);
    if (it.type === "line") { it.x2 = clamp(it.x2 + dx, -W, 2 * W); it.y2 = clamp(it.y2 + dy, -H, 2 * H); }
  }

  function add(kind, extra = {}) {
    if (design.items.length >= options.most_items) { note(`A design can have at most ${options.most_items} items.`, "error"); return; }
    design.items.push({ ...(DEFAULTS[kind] ? DEFAULTS[kind]() : {}), ...extra });
    selected = design.items.length - 1;
    renderControls(); preview();
  }
  for (const button of document.querySelectorAll("[data-add]")) {
    button.onclick = () => (button.dataset.add === "photo" ? $("design-photo").click() : add(button.dataset.add));
  }
  $("design-photo").onchange = async () => {
    const file = $("design-photo").files[0];
    $("design-photo").value = "";
    if (!file) return;
    note("Adding the photo…", "small");
    const data = new FormData(); data.append("photo", file);
    const response = await fetch("api/photos", { method: "POST", body: data, headers: HEADERS });
    const answer = await response.json();
    if (!response.ok) { note(answer.error, "error"); return; }
    add("photo", { type: "photo", photo: answer.id, fit: "fill", x: 0, y: 0, w: W, h: H });
  };

  // The controls for the selected item, and the list of layers.
  function renderControls() {
    const panel = $("inspector"), it = item();
    panel.hidden = !it;
    $("layers-wrap").hidden = !design.items.length;
    renderLayers();
    if (!it) { panel.innerHTML = ""; return; }
    panel.innerHTML = "";
    const add = (...nodes) => panel.append(...nodes);
    const el = (tag, props = {}, ...children) => { const node = Object.assign(document.createElement(tag), props); node.append(...children); return node; };
    const field = (label, control) => {
      if (["INPUT", "SELECT", "TEXTAREA"].includes(control.tagName)) control.setAttribute("aria-label", label);
      else control.setAttribute("aria-label", label.replace(/ \(.*/, ""));
      return el("div", { className: "field" }, el("span", { textContent: label }), control);
    };
    const number = (key, low, high, label) => {
      const input = el("input", { type: "number", min: low, max: high, step: 1, value: it[key], inputMode: "numeric" });
      input.onchange = () => { const value = parseInt(input.value, 10); if (!Number.isNaN(value)) { it[key] = clamp(value, low, high); preview(); } };
      return field(label, input);
    };

    add(el("strong", {}, NAMES[it.type] || "Item"));
    if (it.type === "text") {
      const text = el("textarea", { value: it.text, maxLength: options.longest_text, rows: 2 });
      text.style.minHeight = "56px";
      text.oninput = () => { it.text = text.value; if (text.value.trim()) preview(); };
      add(field("Text (♥ and ❤️ show as red hearts)", text));
      const font = el("select");
      for (const f of options.fonts) font.append(el("option", { value: f.name, textContent: `${f.label} (${f.name})`, selected: f.name === it.font }));
      font.onchange = () => { it.font = font.value; preview(); };
      add(field("Font", font));
      const speeds = el("div", { className: "row seg", role: "group" });
      for (const s of options.speeds) {
        const b = el("button", { textContent: s.label });
        b.setAttribute("aria-pressed", s.value === it.scroll);
        b.onclick = () => { it.scroll = s.value; renderControls(); preview(); };
        speeds.append(b);
      }
      add(field(it.scroll ? "Scroll (moves left, from its left edge to the side of the panel)" : "Scroll", speeds));
    }
    if (it.type === "icon") {
      const grid = el("div", { className: "icons", role: "group", ariaLabel: "Icon" });
      for (const icon of options.icons) {
        const b = el("button", { title: icon.name, ariaLabel: icon.name });
        b.setAttribute("aria-pressed", icon.name === it.icon);
        b.append(sprite(icon));
        b.onclick = () => { it.icon = icon.name; it.color = icon.color; renderControls(); preview(); };
        grid.append(b);
      }
      add(field("Icon", grid));
      const sizes = el("div", { className: "row seg", role: "group" });
      for (const size of [1, 2, 3, 4]) {
        const b = el("button", { textContent: `${size}×` });
        b.setAttribute("aria-pressed", size === it.size);
        b.onclick = () => { it.size = size; renderControls(); preview(); };
        sizes.append(b);
      }
      add(field("Size", sizes));
    }
    if (it.type === "photo") {
      const fits = el("div", { className: "row seg", role: "group" });
      for (const [value, label] of [["fill", "Fill"], ["whole", "Whole photo"]]) {
        const b = el("button", { textContent: label });
        b.setAttribute("aria-pressed", it.fit === value);
        b.onclick = () => { it.fit = value; renderControls(); preview(); };
        fits.append(b);
      }
      add(field("Fit", fits));
      const presets = el("div", { className: "row" });
      for (const [label, box] of [["Whole panel", [0, 0, W, H]], ["Left half", [0, 0, W / 2, H]], ["Right half", [W / 2, 0, W / 2, H]], ["Small", [0, 0, 16, 16]]]) {
        const b = el("button", { textContent: label });
        b.onclick = () => { [it.x, it.y, it.w, it.h] = box; renderControls(); preview(); };
        presets.append(b);
      }
      add(field("Size", presets), el("div", { className: "two" }, number("w", 1, 2 * W, "Width"), number("h", 1, 2 * H, "Height")));
    }
    if (it.type === "rect") {
      add(el("div", { className: "two" }, number("w", 1, 2 * W, "Width"), number("h", 1, 2 * H, "Height")));
      const fills = el("div", { className: "row seg", role: "group" });
      for (const [value, label] of [[true, "Filled"], [false, "Outline"]]) {
        const b = el("button", { textContent: label });
        b.setAttribute("aria-pressed", it.filled === value);
        b.onclick = () => { it.filled = value; renderControls(); preview(); };
        fills.append(b);
      }
      add(field("Style", fills));
    }
    if (it.type === "line") add(el("div", { className: "two" }, number("x2", -W, 2 * W, "End across"), number("y2", -H, 2 * H, "End down")));

    if (it.type !== "photo") {
      const colors = el("div", { className: "row", role: "group" });
      for (const value of COLORS) {
        const b = el("button", { className: "swatch", ariaLabel: `Color ${value}` });
        b.style.background = value; b.setAttribute("aria-pressed", value === it.color);
        b.onclick = () => { it.color = value; renderControls(); preview(); };
        colors.append(b);
      }
      const custom = el("input", { type: "color", value: it.color, ariaLabel: "Any color" });
      custom.onchange = () => { it.color = custom.value; renderControls(); preview(); };
      colors.append(custom);
      add(field("Color", colors));
    }

    const nudge = (dx, dy) => () => { move(it, dx, dy); renderControls(); preview(); };
    const pad = el("div", { className: "pad" },
      el("span"), el("button", { textContent: "↑", ariaLabel: "Up one LED", onclick: nudge(0, -1) }), el("span"),
      el("button", { textContent: "←", ariaLabel: "Left one LED", onclick: nudge(-1, 0) }),
      el("button", { textContent: "•", ariaLabel: "Center", onclick: () => center(true, true) }),
      el("button", { textContent: "→", ariaLabel: "Right one LED", onclick: nudge(1, 0) }),
      el("span"), el("button", { textContent: "↓", ariaLabel: "Down one LED", onclick: nudge(0, 1) }), el("span"));
    const centers = el("div", { className: "row" },
      el("button", { textContent: "Center across", onclick: () => center(true, false) }),
      el("button", { textContent: "Center down", onclick: () => center(false, true) }));
    add(field(`Position (${it.x}, ${it.y})`, el("div", { className: "row" }, pad, centers)));

    const order = el("div", { className: "row" },
      el("button", { textContent: "Bring forward", disabled: selected === design.items.length - 1, onclick: () => reorder(1) }),
      el("button", { textContent: "Send back", disabled: selected === 0, onclick: () => reorder(-1) }),
      el("button", { textContent: "Duplicate", onclick: duplicate }),
      el("button", { textContent: "Delete", onclick: remove }));
    add(order);
  }

  function center(across, down) {
    const it = item(), box = boxes[selected];
    if (!box) return;
    const dx = across ? Math.round((W - box[2]) / 2) - box[0] : 0;
    const dy = down ? Math.round((H - box[3]) / 2) - box[1] : 0;
    move(it, dx, dy); renderControls(); preview();
  }
  function reorder(step) {
    const to = selected + step;
    if (to < 0 || to >= design.items.length) return;
    [design.items[selected], design.items[to]] = [design.items[to], design.items[selected]];
    selected = to; renderControls(); preview();
  }
  function duplicate() {
    if (design.items.length >= options.most_items) return;
    const copy = JSON.parse(JSON.stringify(item()));
    move(copy, 2, 2);
    design.items.splice(selected + 1, 0, copy);
    selected += 1; renderControls(); preview();
  }
  function remove() {
    design.items.splice(selected, 1);
    selected = Math.min(selected, design.items.length - 1);
    renderControls(); preview();
  }

  function label(it) {
    if (it.type === "text") return `“${it.text.replace(/\s+/g, " ").slice(0, 24)}”${it.scroll ? " (scrolls)" : ""}`;
    if (it.type === "icon") return `${it.icon[0].toUpperCase()}${it.icon.slice(1)} icon`;
    if (it.type === "rect") return it.filled ? "Box" : (it.w === W && it.h === H && !it.x && !it.y ? "Border" : "Outline box");
    return NAMES[it.type];
  }
  function renderLayers() {
    const list = $("layers");
    list.innerHTML = "";
    design.items.map((it, index) => ({ it, index })).reverse().forEach(({ it, index }) => {
      const li = document.createElement("li");
      li.className = index === selected ? "on" : "";
      const what = document.createElement("span"); what.className = "what"; what.textContent = label(it);
      li.append(what);
      li.onclick = () => { selected = index; renderControls(); paint(); };
      list.append(li);
    });
  }

  function sprite(icon) {
    const rows = icon.rows, canvas = document.createElement("canvas");
    canvas.width = Math.max(rows[0].length, rows.length); canvas.height = canvas.width;
    const ctx = canvas.getContext("2d"); ctx.fillStyle = icon.color;
    const ox = Math.floor((canvas.width - rows[0].length) / 2), oy = Math.floor((canvas.height - rows.length) / 2);
    rows.forEach((row, y) => [...row].forEach((bit, x) => bit === "#" && ctx.fillRect(ox + x, oy + y, 1, 1)));
    return canvas;
  }

  // Sending, saving, and starting over.
  const message = (text, kind) => { $("message").className = kind; $("message").textContent = text; };
  $("design-send").onclick = async () => {
    if (!design.items.length) { message("Add something to the design first.", "error"); return; }
    $("design-send").disabled = true; message("Sending…", "small");
    try {
      const response = await fetch("api/design/send", {
        method: "POST", headers: { ...HEADERS, "Content-Type": "application/json" }, body: JSON.stringify({ design }),
      });
      const answer = await response.json();
      if (!response.ok) throw new Error(answer.error);
      message("Sent ♥ It stays on the panel until it is marked as seen.", "ok");
      refresh();
    } catch (error) { message(error.message, "error"); } finally { $("design-send").disabled = false; }
  };
  $("design-save").onclick = async () => {
    if (!design.items.length) { message("Add something to the design first.", "error"); return; }
    const name = prompt("Name this design, for example “Good morning”:");
    if (!name) return;
    const response = await fetch("api/designs", {
      method: "POST", headers: { ...HEADERS, "Content-Type": "application/json" }, body: JSON.stringify({ name, design }),
    });
    const answer = await response.json();
    if (!response.ok) { message(answer.error, "error"); return; }
    message(`Saved “${answer.name}”.`, "ok"); loadSaved();
  };
  $("design-new").onclick = () => {
    if (design.items.length && !confirm("Clear the design and start over?")) return;
    design = { items: [] }; selected = -1; renderControls(); preview();
  };
  async function loadSaved() {
    const saved = await (await fetch("api/designs")).json();
    $("saved-wrap").hidden = !saved.length;
    $("saved").innerHTML = "";
    for (const kept of saved) {
      const li = document.createElement("li");
      const what = document.createElement("span"); what.className = "what"; what.textContent = kept.name;
      const buttons = document.createElement("span"); buttons.className = "row";
      const open = document.createElement("button"); open.textContent = "Open";
      open.onclick = () => {
        if (design.items.length && !confirm(`Replace the current design with “${kept.name}”?`)) return;
        design = JSON.parse(JSON.stringify(kept.design)); selected = design.items.length - 1;
        renderControls(); preview(); message(`Opened “${kept.name}”.`, "small");
        $("stage").scrollIntoView({ behavior: "smooth", block: "center" });
      };
      const del = document.createElement("button"); del.textContent = "Delete";
      del.onclick = async () => {
        if (!confirm(`Delete the saved design “${kept.name}”?`)) return;
        await fetch(`api/designs/${kept.id}`, { method: "DELETE", headers: HEADERS });
        loadSaved();
      };
      buttons.append(open, del);
      li.append(what, buttons);
      $("saved").append(li);
    }
  }

  renderControls(); preview(); loadSaved();
  document.body.dataset.editor = "ready";
})();
