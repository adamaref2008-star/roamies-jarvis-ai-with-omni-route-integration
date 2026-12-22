// Outfits, auras, tricks and the focus ring. Drawn on two layers of their own (behind and in front of the
// companion), following wherever it is. Nothing here takes clicks.
(() => {
  const R = window.Roamie, TAU = Math.PI * 2, rand = (a, b) => a + Math.random() * (b - a);
  const layer = (z) => { const c = document.createElement('canvas'); c.style.cssText = `position:fixed;inset:0;pointer-events:none;z-index:${z}`; document.body.appendChild(c); return c; };
  let back, front, bx, fx, W = 0, H = 0, dpr = 1;
  const state = { hat: 'none', aura: 'none', timer: null };
  const bits = [], shows = [];
  const size = () => {
    dpr = window.devicePixelRatio || 1;
    if (W === innerWidth && H === innerHeight) return;
    W = innerWidth; H = innerHeight;
    for (const c of [back, front]) { c.width = W * dpr; c.height = H * dpr; c.style.width = W + 'px'; c.style.height = H + 'px'; }
  };
  const agent = () => R.tiles?.find((t) => t.creature?.agent)?.creature.agent;
  const where = () => {
    const a = agent();
    if (!a || a.visible === false) return null;
    const p = a.pos; if (!p) return null;
    const x = p.x ?? p[0], y = p.y ?? p[1];
    const d = R.danceOffset?.(p.r ?? 36);
    return Number.isFinite(x) ? { x: x + (d?.dx ?? 0), y: y + (d?.dy ?? 0), r: p.r ?? 36 } : null;
  };
  const poly = (c, pts, fill, edge) => { c.beginPath(); pts.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y))); c.closePath(); c.fillStyle = fill; c.fill(); if (edge) { c.strokeStyle = edge; c.lineWidth = 1.5; c.stroke(); } };
  const dot = (c, x, y, r, col) => { c.beginPath(); c.arc(x, y, Math.max(0, r), 0, TAU); c.fillStyle = col; c.fill(); };
  const starPath = (c, x, y, r, col, a = 0) => poly(c, Array.from({ length: 10 }, (_, i) => { const q = a - Math.PI / 2 + (i / 10) * TAU, d = i % 2 ? r * 0.45 : r; return [x + Math.cos(q) * d, y + Math.sin(q) * d]; }), col);
  const heart = (c, x, y, s, col) => { c.beginPath(); c.moveTo(x, y + s * 0.8); c.bezierCurveTo(x - s * 1.5, y - s * 0.2, x - s * 0.6, y - s * 1.2, x, y - s * 0.35); c.bezierCurveTo(x + s * 0.6, y - s * 1.2, x + s * 1.5, y - s * 0.2, x, y + s * 0.8); c.fillStyle = col; c.fill(); };

  // ── outfits: drawn with the companion's centre at 0,0 and its radius r ──
  const HATS = {
    crown: (c, r) => { poly(c, [[-r * 0.6, -r * 0.82], [-r * 0.72, -r * 1.42], [-r * 0.3, -r * 1.08], [0, -r * 1.55], [r * 0.3, -r * 1.08], [r * 0.72, -r * 1.42], [r * 0.6, -r * 0.82]], '#ffd23f', '#a86f00'); for (const x of [-0.3, 0, 0.3]) dot(c, x * r, -r * 0.94, r * 0.07, x ? '#4cc3ff' : '#ff4f6d'); },
    wizard: (c, r, t) => { poly(c, [[-r * 0.66, -r * 0.82], [r * 0.14 + Math.sin(t * 2) * r * 0.08, -r * 1.9], [r * 0.66, -r * 0.82]], '#4b35a8', '#241560'); c.beginPath(); c.ellipse(0, -r * 0.82, r * 0.95, r * 0.17, 0, 0, TAU); c.fillStyle = '#3a2787'; c.fill(); starPath(c, -r * 0.05, -r * 1.2, r * 0.13, '#ffe066', t); starPath(c, r * 0.2, -r * 1.0, r * 0.08, '#ffe066', -t); },
    party: (c, r, t) => { poly(c, [[-r * 0.45, -r * 0.82], [0, -r * 1.7], [r * 0.45, -r * 0.82]], '#ff5fa2'); for (const k of [0.25, 0.55]) poly(c, [[-r * 0.45 * (1 - k), -r * (0.82 + 0.88 * k)], [r * 0.45 * (1 - k), -r * (0.82 + 0.88 * k)], [r * 0.45 * (0.85 - k), -r * (0.95 + 0.88 * k)], [-r * 0.45 * (0.85 - k), -r * (0.95 + 0.88 * k)]], '#4ce0ff'); dot(c, 0, -r * 1.72, r * 0.14, '#ffe066'); },
    headphones: (c, r, t) => { c.beginPath(); c.arc(0, -r * 0.05, r * 1.04, Math.PI * 1.08, Math.PI * 1.92); c.strokeStyle = '#2b3447'; c.lineWidth = r * 0.15; c.stroke(); for (const s of [-1, 1]) { c.beginPath(); c.roundRect(s * r * 1.0 - r * 0.17, -r * 0.3, r * 0.34, r * 0.66, r * 0.14); c.fillStyle = '#39465f'; c.fill(); dot(c, s * r * 1.0, r * 0.03, r * 0.09, '#4ce0ff'); } for (let i = 0; i < 2; i++) { const u = (t * 0.6 + i * 0.5) % 1; c.globalAlpha = 1 - u; c.fillStyle = '#ffffff'; c.font = `${r * 0.42}px sans-serif`; c.fillText(i ? '♪' : '♫', r * (1.15 + u * 0.5), -r * (0.4 + u * 0.9)); c.globalAlpha = 1; } },
    shades: (c, r) => { for (const s of [-1, 1]) { c.beginPath(); c.roundRect(s * r * 0.34 - r * 0.27, -r * 0.26, r * 0.54, r * 0.33, r * 0.1); c.fillStyle = '#0b0f18'; c.fill(); c.strokeStyle = '#9fb4d8'; c.lineWidth = 1.5; c.stroke(); c.beginPath(); c.moveTo(s * r * 0.45, -r * 0.2); c.lineTo(s * r * 0.3, 0); c.strokeStyle = '#ffffff66'; c.stroke(); } c.beginPath(); c.moveTo(-r * 0.08, -r * 0.17); c.lineTo(r * 0.08, -r * 0.17); c.strokeStyle = '#9fb4d8'; c.lineWidth = 2; c.stroke(); },
    bow: (c, r) => { for (const s of [-1, 1]) poly(c, [[0, -r * 0.95], [s * r * 0.55, -r * 1.28], [s * r * 0.55, -r * 0.68]], '#ff4f8b', '#a3184d'); dot(c, 0, -r * 0.95, r * 0.14, '#ff86b0'); },
    halo: (c, r, t) => { c.beginPath(); c.ellipse(0, -r * 1.25 + Math.sin(t * 2) * r * 0.06, r * 0.6, r * 0.16, 0, 0, TAU); c.strokeStyle = '#ffe066'; c.lineWidth = r * 0.11; c.shadowColor = '#ffe066'; c.shadowBlur = 12; c.stroke(); c.shadowBlur = 0; },
    sprout: (c, r, t) => { const s = Math.sin(t * 2.4) * r * 0.08; c.beginPath(); c.moveTo(0, -r * 0.82); c.quadraticCurveTo(s * 0.3, -r * 1.1, s, -r * 1.3); c.strokeStyle = '#3fae52'; c.lineWidth = r * 0.09; c.stroke(); for (const d of [-1, 1]) { c.beginPath(); c.ellipse(s + d * r * 0.22, -r * 1.36, r * 0.24, r * 0.12, d * -0.5, 0, TAU); c.fillStyle = '#6fe07f'; c.fill(); } },
  };

  // ── auras and trails ──
  const spawn = (o) => bits.length < 500 && bits.push({ life: 1, decay: 0.8, vx: 0, vy: 0, g: 0, ...o });
  const AURAS = {
    sparkles: (p, t) => Math.random() < 0.35 && spawn({ kind: 'star', x: p.x + rand(-1.4, 1.4) * p.r, y: p.y + rand(-1.4, 1.4) * p.r, s: rand(2, 6), col: '#fff3a8', decay: 1.3 }),
    hearts: (p) => Math.random() < 0.08 && spawn({ kind: 'heart', x: p.x + rand(-1, 1) * p.r, y: p.y, vy: -34, s: rand(4, 8), col: '#ff6f9f', decay: 0.55 }),
    bubbles: (p) => Math.random() < 0.14 && spawn({ kind: 'bubble', x: p.x + rand(-1.1, 1.1) * p.r, y: p.y + p.r, vy: -28, vx: rand(-8, 8), s: rand(3, 9), col: '#bfeaff', decay: 0.45 }),
    snow: (p) => Math.random() < 0.22 && spawn({ kind: 'dot', x: p.x + rand(-1.8, 1.8) * p.r, y: p.y - p.r * 1.8, vy: 30, vx: rand(-10, 10), s: rand(1.5, 3.5), col: '#ffffff', decay: 0.4 }),
    flames: (p) => { for (let i = 0; i < 2; i++) spawn({ kind: 'dot', x: p.x + rand(-0.8, 0.8) * p.r, y: p.y + p.r * 0.7, vy: rand(-80, -45), s: rand(4, 10), col: ['#ff4a1f', '#ff9a1f', '#ffe066'][i + (Math.random() < 0.3 ? 1 : 0)], decay: 1.4, shrink: true }); },
    music: (p) => Math.random() < 0.05 && spawn({ kind: 'note', x: p.x + rand(-1.2, 1.2) * p.r, y: p.y - p.r * 0.5, vy: -30, vx: rand(-12, 12), s: rand(12, 20), col: ['#4ce0ff', '#ff86b0', '#ffe066'][(Math.random() * 3) | 0], decay: 0.5 }),
  };
  const RINGS = {                                        // auras that are shapes, not particles
    moons: (c, p, t) => { for (let i = 0; i < 3; i++) { const a = t * (1 + i * 0.35) + i * 2.1, x = p.x + Math.cos(a) * p.r * 1.6, y = p.y + Math.sin(a) * p.r * 0.55; dot(c, x, y, p.r * (0.1 + 0.03 * i), ['#ffe066', '#7ad7ff', '#ff86b0'][i]); } },
    rainbow: (c, p, t) => { ['#ff5b5b', '#ffb13b', '#ffe94a', '#56e06b', '#4cc3ff', '#a678ff'].forEach((col, i) => { c.beginPath(); c.arc(p.x, p.y, p.r * 1.3 + i * 3.5, t * 1.2 + i * 0.25, t * 1.2 + i * 0.25 + 3.6); c.strokeStyle = col; c.lineWidth = 3; c.stroke(); }); },
    hologram: (c, p, t) => { c.strokeStyle = '#7fe7ff'; for (let i = 0; i < 3; i++) { const u = (t * 0.5 + i / 3) % 1; c.globalAlpha = Math.sin(u * Math.PI) * 0.8; c.lineWidth = 1.5; c.beginPath(); c.ellipse(p.x, p.y + p.r * (1.2 - u * 2.4), p.r * 1.25, p.r * 0.3, 0, 0, TAU); c.stroke(); } c.globalAlpha = 1; },
  };

  // ── tricks: one-off shows ──
  const burst = (x, y, n, speed, extra) => { for (let i = 0; i < n; i++) { const a = rand(0, TAU), v = rand(speed * 0.3, speed); spawn({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, ...extra() }); } };
  const hue = () => `hsl(${rand(0, 360) | 0} 95% 65%)`;
  const TRICKS = {
    fireworks: (p) => ({ dur: 3.2, next: 0, run(t, dt) { if (t > this.next && t < 2.4) { this.next = t + 0.38; const col = hue(); burst(p.x + rand(-220, 120), p.y + rand(-260, -60), 46, 190, () => ({ kind: 'spark', col, s: 2.6, g: 110, decay: 0.75 })); } } }),
    confetti: (p) => { burst(p.x, p.y - p.r, 160, 380, () => ({ kind: 'confetti', col: hue(), s: rand(4, 8), g: 420, decay: 0.42, a: rand(0, TAU), spin: rand(-9, 9) })); return { dur: 2.4 }; },
    meteors: () => ({ dur: 3.4, next: 0, run(t) { if (t > this.next && t < 2.8) { this.next = t + 0.09; spawn({ kind: 'meteor', x: rand(W * 0.15, W * 1.15), y: -20, vx: -430, vy: 520, s: rand(2, 4), col: ['#ffd27a', '#7ad7ff', '#ffffff'][(Math.random() * 3) | 0], decay: 0.6 }); } } }),
    hearts: (p) => ({ dur: 3, run() { if (Math.random() < 0.6) spawn({ kind: 'heart', x: p.x + rand(-160, 90), y: p.y + rand(-20, 40), vy: rand(-150, -60), s: rand(5, 13), col: ['#ff4f8b', '#ff86b0', '#ffc2d6'][(Math.random() * 3) | 0], decay: 0.5 }); } }),
    portal: (p) => ({ dur: 2.6, draw(c, t) { const grow = Math.max(0, Math.min(1, t * 2.5, (2.6 - t) * 2.5)); for (let i = 0; i < 7; i++) { c.beginPath(); c.ellipse(p.x, p.y, p.r * (0.6 + i * 0.3) * grow, p.r * (0.6 + i * 0.3) * grow * 0.92, 0, t * (5 - i * 0.5) + i, t * (5 - i * 0.5) + i + 4.2); c.strokeStyle = i % 2 ? '#b388ff' : '#4ce0ff'; c.lineWidth = 4 - i * 0.4; c.stroke(); } } }),
    lightning: (p) => ({ dur: 1.8, draw(c, t) { if (Math.sin(t * 40) < -0.2) return; for (let k = 0; k < 6; k++) { const a = (k / 6) * TAU + Math.floor(t * 12); c.beginPath(); c.moveTo(p.x, p.y); for (let i = 1; i <= 7; i++) { const d = i * p.r * 0.42; c.lineTo(p.x + Math.cos(a) * d + rand(-14, 14), p.y + Math.sin(a) * d + rand(-14, 14)); } c.strokeStyle = '#fff9c4'; c.lineWidth = 2; c.shadowColor = '#ffd21f'; c.shadowBlur = 14; c.stroke(); c.shadowBlur = 0; } } }),
    shockwave: (p) => ({ dur: 1.6, draw(c, t) { for (let i = 0; i < 3; i++) { const u = t - i * 0.18; if (u <= 0 || u > 1.2) continue; c.globalAlpha = 1 - u / 1.2; c.beginPath(); c.arc(p.x, p.y, p.r + u * 420, 0, TAU); c.strokeStyle = '#ffffff'; c.lineWidth = 9 * (1 - u / 1.2) + 1; c.stroke(); c.globalAlpha = 1; } } }),
    galaxy: (p) => ({ dur: 4, draw(c, t) { const grow = Math.max(0, Math.min(1, t, 4 - t)); for (let i = 0; i < 220; i++) { const d = p.r * 0.8 + (i % 110) * 1.7 * grow, a = (i % 3) * (TAU / 3) + i * 0.045 + t * 1.6 - d * 0.012; c.globalAlpha = grow * (1 - (i % 110) / 130); dot(c, p.x + Math.cos(a) * d, p.y + Math.sin(a) * d * 0.55, 1 + (i % 4) * 0.6, ['#ffffff', '#9fd4ff', '#e9b8ff'][i % 3]); } c.globalAlpha = 1; } }),
  };

  const paintBit = (c, b) => {
    c.globalAlpha = Math.max(0, Math.min(1, b.life * 1.4));
    const s = b.shrink ? b.s * b.life : b.s;
    if (b.kind === 'star') starPath(c, b.x, b.y, s * Math.sin(Math.min(1, b.life) * Math.PI), b.col);
    else if (b.kind === 'heart') heart(c, b.x, b.y, s, b.col);
    else if (b.kind === 'bubble') { c.beginPath(); c.arc(b.x, b.y, s, 0, TAU); c.strokeStyle = b.col; c.lineWidth = 1.4; c.stroke(); dot(c, b.x - s * 0.35, b.y - s * 0.35, s * 0.2, '#ffffff'); }
    else if (b.kind === 'note') { c.fillStyle = b.col; c.font = `${s}px sans-serif`; c.fillText('♪', b.x, b.y); }
    else if (b.kind === 'confetti') { c.save(); c.translate(b.x, b.y); c.rotate(b.a); c.fillStyle = b.col; c.fillRect(-s / 2, -s / 4, s, s / 2); c.restore(); }
    else if (b.kind === 'meteor' || b.kind === 'spark') { const k = b.kind === 'meteor' ? 0.11 : 0.045; c.beginPath(); c.moveTo(b.x, b.y); c.lineTo(b.x - b.vx * k, b.y - b.vy * k); c.strokeStyle = b.col; c.lineWidth = s; c.lineCap = 'round'; c.stroke(); }
    else dot(c, b.x, b.y, s, b.col);
    c.globalAlpha = 1;
  };

  let last = 0, clock = 0, dirty = false;
  const frame = (ms) => {
    requestAnimationFrame(frame);
    const dt = Math.min(0.05, (ms - last) / 1000 || 0.016); last = ms; clock += dt;
    const p = where();
    if (state.timer && Date.now() >= state.timer.end) { state.timer = null; play('confetti'); }
    const busy = bits.length || shows.length || (p && (state.hat !== 'none' || state.aura !== 'none' || state.timer));
    if (!busy && !dirty) return;
    size();
    for (const c of [bx, fx]) { c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, H); }
    dirty = !!busy;
    if (p) {
      AURAS[state.aura]?.(p, clock);
      RINGS[state.aura]?.(bx, p, clock);
      if (HATS[state.hat]) { fx.save(); fx.translate(p.x, p.y); HATS[state.hat](fx, p.r, clock); fx.restore(); }
      const tm = state.timer;
      if (tm) {
        const left = Math.max(0, (tm.end - Date.now()) / 1000), share = left / tm.total, rr = p.r * 1.75;
        fx.beginPath(); fx.arc(p.x, p.y, rr, 0, TAU); fx.strokeStyle = 'rgba(10,16,28,0.55)'; fx.lineWidth = 6; fx.stroke();
        fx.beginPath(); fx.arc(p.x, p.y, rr, -Math.PI / 2, -Math.PI / 2 + TAU * share); fx.strokeStyle = share < 0.15 ? '#ff6f6f' : '#6fffb0'; fx.stroke();
        const text = `${Math.floor(left / 60)}:${String(Math.floor(left % 60)).padStart(2, '0')}`;
        fx.font = 'bold 13px ui-monospace, monospace'; fx.textAlign = 'center';
        const y = p.y + rr + 18 > H - 4 ? p.y - rr - 10 : p.y + rr + 16;
        fx.fillStyle = 'rgba(10,16,28,0.85)'; fx.beginPath(); fx.roundRect(p.x - 28, y - 13, 56, 18, 9); fx.fill();
        fx.fillStyle = '#ffffff'; fx.fillText(text, p.x, y); fx.textAlign = 'left';
      }
    }
    for (let i = shows.length - 1; i >= 0; i--) {
      const s = shows[i]; s.t += dt;
      s.run?.(s.t, dt); s.draw?.(fx, s.t);
      if (s.t >= s.dur) shows.splice(i, 1);
    }
    for (let i = bits.length - 1; i >= 0; i--) {
      const b = bits[i];
      b.life -= b.decay * dt; b.vy += b.g * dt; b.x += b.vx * dt; b.y += b.vy * dt; if (b.spin) b.a += b.spin * dt;
      if (b.life <= 0 || b.y > H + 40) { bits.splice(i, 1); continue; }
      paintBit(fx, b);
    }
  };
  const play = (name) => {
    const make = TRICKS[name], p = where() || { x: innerWidth - 90, y: innerHeight - 90, r: 36 };
    if (make) shows.push({ t: 0, ...make(p) });
  };

  // ── dancing: a gentle bob and sway of the companion itself, on the beat of what's playing ──
  const groove = { on: false, at: -1e9, n: 0 };
  R.danceOffset = (r) => {
    if (!groove.on) return null;
    const since = (performance.now() - groove.at) / 1000;
    const u = Math.min(1, since / 0.45), hop = Math.sin(u * Math.PI), side = groove.n % 2 ? 1 : -1;
    const glide = side * (1 - 2 * Math.pow(1 - u, 2));      // drifts from the last side to this one
    const land = since < 0.14 ? 1 - since / 0.14 : 0;
    return { dx: glide * r * 0.09, dy: -hop * r * 0.14, tilt: glide * 0.09, sx: 1 + land * 0.05, sy: 1 - land * 0.05 };
  };
  const stayOut = () => { const a = agent(); if (a && a.visible === false) a.show(); };
  const dance = (on) => { groove.on = !!on; R.dancing = groove.on; if (on) stayOut(); };
  const beat = () => {
    if (!groove.on) return;
    groove.at = performance.now(); groove.n++; stayOut();
    const p = where();
    if (p && groove.n % 4 === 0) spawn({ kind: 'note', x: p.x + (groove.n % 8 ? 1 : -1) * p.r * 1.1, y: p.y - p.r * 0.6, vy: -26, s: 15, col: ['#8fe3ff', '#ff8fc7', '#ffe27a'][(groove.n / 4) % 3], decay: 0.7 });
  };

  // the user's own picture as a design: it breathes, and talks with a little bounce
  R.ownPicture = (url) => {
    const img = new Image(); img.src = url;
    const draw = (b, x, y, r, st) => {
      if (!img.complete || !img.naturalWidth) return;
      const c = b.ctx, v = st.voice ?? (st.mode === 'talk' ? 0.6 : 0), squish = 1 + Math.sin(st.t * 2.6) * 0.025 + v * 0.06 * Math.sin(st.t * 14);
      c.save(); c.translate(x, y); c.rotate(Math.sin(st.t * 1.3) * 0.04); c.scale(2 - squish, squish);
      c.drawImage(img, -r * 1.3, -r * 1.3, r * 2.6, r * 2.6); c.restore();
    };
    R.people = R.people || {};
    R.people.custom = { ...(R.people.owl || {}), body: draw };
  };
  R.extras = {
    hats: Object.keys(HATS), auras: [...Object.keys(AURAS), ...Object.keys(RINGS)], tricks: Object.keys(TRICKS),
    set(o) { if (o.hat !== undefined) state.hat = o.hat || 'none'; if (o.aura !== undefined) state.aura = o.aura || 'none'; },
    trick: play, dance, beat,
    timer(minutes) { state.timer = minutes > 0 ? { total: minutes * 60, end: Date.now() + minutes * 60000 } : null; },
    get state() { return { ...state }; },
  };
  const start = () => { back = layer(0); front = layer(40); bx = back.getContext('2d'); fx = front.getContext('2d'); requestAnimationFrame(frame); };
  if (document.body) start(); else addEventListener('DOMContentLoaded', start);
})();
