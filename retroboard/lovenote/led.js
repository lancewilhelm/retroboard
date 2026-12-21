// Draws frames as a panel of round LEDs, seen straight on, like the real panel. From the retroboard-flight project.
// The server sends frames as: "LED1", then frame count, width, and height (16-bit numbers), then each frame's
// duration in milliseconds, then the RGB bytes of every frame.
window.Led = (() => {
  async function load(url, init) {
    const response = await fetch(url, init);
    if (!response.ok) {
      let message = `The picture did not load (${response.status}).`;
      try { message = (await response.json()).error || message; } catch { /* Keep the plain message. */ }
      throw new Error(message);
    }
    return { frames: parse(await response.arrayBuffer()), response };
  }

  function parse(buffer) {
    const view = new DataView(buffer);
    if (String.fromCharCode(...new Uint8Array(buffer, 0, 4)) !== "LED1") throw new Error("That is not a panel picture.");
    const count = view.getUint16(4), width = view.getUint16(6), height = view.getUint16(8);
    let offset = 10 + count * 2;
    const frames = [];
    for (let i = 0; i < count; i++) {
      frames.push({ pixels: new Uint8Array(buffer, offset, width * height * 3), ms: view.getUint16(10 + i * 2) });
      offset += width * height * 3;
    }
    return { width, height, frames };
  }

  function dot(context, x, y, size, offset, start, stops) {
    const fill = context.createRadialGradient(x - offset, y - offset, start, x, y, size);
    for (const [at, color] of stops) fill.addColorStop(at, color);
    context.fillStyle = fill;
    context.beginPath();
    context.arc(x, y, size, 0, 2 * Math.PI);
    context.fill();
  }

  class Panel {
    // ``holder`` is an element with the panel's shape. The canvas fills it.
    constructor(holder, label = "Picture of the panel") {
      this.holder = holder;
      this.canvas = document.createElement("canvas");
      this.canvas.setAttribute("role", "img");
      this.canvas.setAttribute("aria-label", label);
      Object.assign(this.canvas.style, { display: "block", width: "100%", height: "100%" });
      holder.replaceChildren(this.canvas);
      this.unlit = document.createElement("canvas");
      this.picture = null;
      this.index = 0;
      this.timer = 0;
      this.playing = true;
      this.resizing = new ResizeObserver(() => this.draw());
      this.resizing.observe(holder);
    }

    show(picture) {
      this.picture = picture;
      this.index = 0;
      this.restart();
    }

    play(on) {
      if (this.playing === on) return;
      this.playing = on;
      this.restart();
    }

    restart() {
      clearTimeout(this.timer);
      this.draw();
      this.next();
    }

    next() {
      const picture = this.picture;
      if (!this.playing || !picture || picture.frames.length < 2) return;
      if (!this.holder.isConnected) { this.destroy(); return; }  // The page replaced this panel.
      this.timer = setTimeout(() => {
        if (this.picture !== picture) return;
        this.index = (this.index + 1) % picture.frames.length;
        this.draw();
        this.next();
      }, Math.max(16, picture.frames[this.index].ms));
    }

    prepare(columns, rows) {
      const scale = window.devicePixelRatio || 1;
      // A whole number of device pixels per LED keeps every dot identical.
      const step = Math.max(3, Math.floor((this.holder.clientWidth * scale) / columns));
      const width = step * columns, height = step * rows;
      if (this.canvas.width !== width || this.canvas.height !== height) {
        this.canvas.width = this.unlit.width = width;
        this.canvas.height = this.unlit.height = height;
        const context = this.unlit.getContext("2d");
        for (let y = 0; y < rows; y++)
          for (let x = 0; x < columns; x++)
            dot(context, (x + 0.5) * step, (y + 0.5) * step, step * 0.4, step * 0.12, 0, [[0, "#303438"], [1, "#16191b"]]);
      }
      return step;
    }

    draw() {
      const picture = this.picture;
      if (!picture || !this.holder.isConnected || !this.holder.clientWidth) return;
      const { width: columns, height: rows } = picture;
      const pixels = picture.frames[this.index].pixels;
      const step = this.prepare(columns, rows);
      const radius = step * 0.4;
      const context = this.canvas.getContext("2d");
      context.clearRect(0, 0, this.canvas.width, this.canvas.height);
      context.drawImage(this.unlit, 0, 0);
      const lit = [];
      for (let i = 0; i < columns * rows; i++) {
        const r = pixels[i * 3], g = pixels[i * 3 + 1], b = pixels[i * 3 + 2];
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

    destroy() {
      clearTimeout(this.timer);
      this.resizing.disconnect();
      this.picture = null;
    }
  }

  // Animate only the panels that are on screen, so that a long list of notes does not keep the phone busy.
  const visible = new IntersectionObserver((entries) => {
    for (const entry of entries) entry.target.ledPanel?.play(entry.isIntersecting);
  });
  function watch(panel) {
    panel.holder.ledPanel = panel;
    visible.observe(panel.holder);
    return panel;
  }

  // A panel that loads its frames the first time it comes on screen.
  const waiting = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      waiting.unobserve(entry.target);
      entry.target.ledLoad?.();
    }
  }, { rootMargin: "200px" });
  function lazy(holder, url, label) {
    const panel = watch(new Panel(holder, label));
    holder.ledLoad = async () => {
      try { panel.show((await load(url)).frames); } catch { holder.textContent = "The picture is not available."; }
    };
    waiting.observe(holder);
    return panel;
  }

  return { load, parse, Panel, watch, lazy };
})();
