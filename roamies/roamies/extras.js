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
  const where = () => {
    const a = R.tiles?.[0]?.creature?.agent;
    if (!a || a.visible === false) return null;
    const p = a.pos; if (!p) return null;
    const x = p.x ?? p[0], y = p.y ?? p[1];
    return Number.isFinite(x) ? { x, y, r: p.r ?? 36 } : null;
  };
  const poly = (c, pts, fill, edge) => { c.beginPath(); pts.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y))); c.closePath(); c.fillStyle = fill; c.fill(); if (edge) { c.strokeStyle = edge; c.lineWidth = 1.5; c.stroke(); } };
  const dot = (c, x, y, r, col) => { c.beginPath(); c.arc(x, y, Math.max(0, r), 0, TAU); c.fillStyle = col; c.fill(); };
  const starPath = (c, x, y, r, col, a = 0) => poly(c, Array.from({ length: 10 }, (_, i) => { const q = a - Math.PI / 2 + (i / 10) * TAU, d = i % 2 ? r * 0.45 : r; return [x + Math.cos(q) * d, y + Math.sin(q) * d]; }), col);
  const heart = (c, x, y, s, col) => { c.beginPath(); c.moveTo(x, y + s * 0.8); c.bezierCurveTo(x - s * 1.5, y - s * 0.2, x - s * 0.6, y - s * 1.2, x, y - s * 0.35); c.bezierCurveTo(x + s * 0.6, y - s * 1.2, x + s * 1.5, y - s * 0.2, x, y + s * 0.8); c.fillStyle = col; c.fill(); };

  // ── outfits: drawn with the companion's centre at 0,0 and its radius r ──
  // One soft style for all of them: rounded shapes, a gentle shade, a plum outline, a shine, and a little bounce.
  const INK = '#4a2a48';
  const fillIt = (c, r, top, bottom) => {
    const g = c.createLinearGradient(0, -r * 1.9, 0, -r * 0.4); g.addColorStop(0, top); g.addColorStop(1, bottom);
    c.fillStyle = g; c.fill(); c.strokeStyle = INK; c.lineWidth = Math.max(1, r * 0.055); c.lineJoin = c.lineCap = 'round'; c.stroke();
  };
  const oval = (c, r, x, y, w, h, a, top, bottom = top) => { c.beginPath(); c.ellipse(x * r, y * r, w * r, h * r, a, 0, TAU); fillIt(c, r, top, bottom); };
  const shape = (c, r, pts, top, bottom = top) => {             // a rounded shape: [x, y] then [cx, cy, x, y] curves
    c.beginPath(); c.moveTo(pts[0][0] * r, pts[0][1] * r);
    for (const q of pts.slice(1)) q.length > 2 ? c.quadraticCurveTo(q[0] * r, q[1] * r, q[2] * r, q[3] * r) : c.lineTo(q[0] * r, q[1] * r);
    c.closePath(); fillIt(c, r, top, bottom);
  };
  const shine = (c, r, x, y, w = 0.1, a = -0.6) => { c.beginPath(); c.ellipse(x * r, y * r, w * r, w * r * 0.45, a, 0, TAU); c.fillStyle = 'rgba(255,255,255,0.75)'; c.fill(); };
  const twinkle = (c, r, x, y, t, col = '#fff6b0') => { const s = 0.09 * (0.6 + 0.4 * Math.sin(t * 4 + x * 9)); poly(c, [[x, y - s * 2], [x + s * 0.5, y - s * 0.5], [x + s * 2, y], [x + s * 0.5, y + s * 0.5], [x, y + s * 2], [x - s * 0.5, y + s * 0.5], [x - s * 2, y], [x - s * 0.5, y - s * 0.5]].map(([a, b]) => [a * r, b * r]), col); };
  const blush = (c, r) => { c.globalAlpha = 0.45; for (const s of [-1, 1]) { c.beginPath(); c.ellipse(s * r * 0.56, r * 0.18, r * 0.17, r * 0.1, 0, 0, TAU); c.fillStyle = '#ff7fae'; c.fill(); } c.globalAlpha = 1; };
  const flower = (c, r, x, y, s, col, a) => { for (let i = 0; i < 5; i++) { const q = a + (i / 5) * TAU; oval(c, r, x + Math.cos(q) * s, y + Math.sin(q) * s, s * 0.8, s * 0.8, 0, col); } dot(c, x * r, y * r, s * r * 0.7, '#ffe27a'); };
  const bowAt = (c, r, x, y, s, col, deep) => { for (const d of [-1, 1]) shape(c, r, [[x, y], [x + d * s * 0.7, y - s * 0.95, x + d * s * 1.3, y - s * 0.4], [x + d * s * 1.6, y, x + d * s * 1.3, y + s * 0.4], [x + d * s * 0.7, y + s * 0.95, x, y]], col, deep); oval(c, r, x, y, s * 0.34, s * 0.38, 0, col, deep); shine(c, r, x - s * 0.8, y - s * 0.35, s * 0.25); };
  const HATS = {
    crown: (c, r, t) => { shape(c, r, [[-0.55, -0.8], [-0.68, -1.3], [-0.45, -1.2, -0.3, -1.05], [-0.15, -1.2, 0, -1.45], [0.15, -1.2, 0.3, -1.05], [0.45, -1.2, 0.68, -1.3], [0.55, -0.8], [0, -0.68, -0.55, -0.8]], '#fff0a0', '#ffc53d');
      for (const [x, y] of [[-0.68, -1.32], [0, -1.48], [0.68, -1.32]]) oval(c, r, x, y, 0.09, 0.09, 0, '#fff6d0', '#ffd257');
      heart(c, 0, -r * 0.92, r * 0.11, '#ff5f93'); for (const x of [-0.33, 0.33]) oval(c, r, x, -0.89, 0.07, 0.07, 0, '#a5e6ff', '#54c4f5'); shine(c, r, -0.38, -1.02); twinkle(c, r, 0.55, -1.55, t); },
    wizard: (c, r, t) => { const s = Math.sin(t * 2) * 0.08; shape(c, r, [[-0.6, -0.82], [-0.35, -1.5, 0.05, -1.75], [0.4 + s, -1.95, 0.72 + s, -1.62], [0.35 + s, -1.68, 0.3, -1.45], [0.45, -1.1, 0.6, -0.82]], '#b9a2ff', '#7c5fe0');
      oval(c, r, 0, -0.8, 0.98, 0.19, 0, '#a58bf5', '#7356d6'); shape(c, r, [[-0.52, -0.98], [0, -0.86, 0.52, -0.98], [0.57, -0.86], [0, -0.72, -0.57, -0.86]], '#ffd6ec', '#ff9fcd');
      oval(c, r, 0.74 + s, -1.6, 0.11, 0.11, 0, '#fff6b0', '#ffd23f'); starPath(c, -r * 0.08, -r * 1.3, r * 0.14, '#fff6b0', t * 0.6); twinkle(c, r, 0.18, -1.14, t); twinkle(c, r, -0.75, -1.45, t + 2); },
    party: (c, r, t) => { c.save(); c.rotate(0.16); shape(c, r, [[-0.46, -0.84], [0, -1.78], [0.46, -0.84], [0, -0.7, -0.46, -0.84]], '#ffc4e1', '#ff7fbb');
      for (const [x, y] of [[-0.14, -1.0], [0.16, -1.14], [-0.05, -1.34], [0.04, -0.9]]) dot(c, x * r, y * r, r * 0.065, '#ffffff');
      for (let i = 0; i < 7; i++) { const a = (i / 7) * TAU; dot(c, Math.cos(a) * r * 0.1, -r * 1.83 + Math.sin(a) * r * 0.1 + Math.sin(t * 5) * r * 0.02, r * 0.09, i % 2 ? '#a5ecff' : '#d8f7ff'); }
      for (let i = 0; i < 6; i++) oval(c, r, -0.38 + i * 0.152, -0.8 + Math.sin((i / 5) * Math.PI) * 0.05, 0.09, 0.09, 0, '#fff6b0', '#ffe066'); c.restore(); },
    headphones: (c, r, t) => { c.beginPath(); c.arc(0, -r * 0.05, r * 1.06, Math.PI * 1.08, Math.PI * 1.92); c.strokeStyle = INK; c.lineWidth = r * 0.2; c.lineCap = 'round'; c.stroke(); c.strokeStyle = '#ffb3d4'; c.lineWidth = r * 0.11; c.stroke();
      for (const d of [-1, 1]) { shape(c, r, [[d * 0.66, -1.0], [d * 0.72, -1.42, d * 0.98, -1.28], [d * 1.02, -1.0, d * 0.94, -0.72]], '#ffc9e0', '#ff93c1'); oval(c, r, d * 1.04, 0.04, 0.22, 0.36, 0, '#ffc9e0', '#ff86ba'); heart(c, d * r * 1.04, r * 0.04, r * 0.11, '#ffffff'); }
      for (let i = 0; i < 2; i++) { const u = (t * 0.6 + i * 0.5) % 1; c.globalAlpha = 1 - u; c.fillStyle = i ? '#8fe3ff' : '#ff9fcd'; c.font = `${r * 0.46}px sans-serif`; c.fillText(i ? '♪' : '♫', r * (1.3 + u * 0.4), -r * (0.4 + u * 0.9)); c.globalAlpha = 1; } },
    shades: (c, r, t) => { blush(c, r); c.beginPath(); c.moveTo(-r * 0.1, -r * 0.14); c.quadraticCurveTo(0, -r * 0.24, r * 0.1, -r * 0.14); c.strokeStyle = INK; c.lineWidth = r * 0.07; c.stroke();
      for (const d of [-1, 1]) { const x = d * 0.36; shape(c, r, [[x, -0.02], [x - 0.42, -0.24, x - 0.16, -0.36], [x - 0.04, -0.4, x, -0.27], [x + 0.04, -0.4, x + 0.16, -0.36], [x + 0.42, -0.24, x, -0.02]], '#ff8fc0', '#e0367f'); shine(c, r, x - 0.14, -0.26, 0.09); } twinkle(c, r, 0.68, -0.44, t, '#ffffff'); },
    bow: (c, r, t) => { c.save(); c.translate(r * 0.42, -r * 0.86); c.rotate(0.28 + Math.sin(t * 2.2) * 0.05); shape(c, r, [[-0.06, 0.02], [-0.3, 0.3, -0.34, 0.5], [-0.2, 0.4, -0.1, 0.46], [-0.02, 0.24, 0.06, 0.02]], '#ff9cc4', '#ff6ba6'); shape(c, r, [[0.02, 0.02], [0.28, 0.22, 0.42, 0.42], [0.26, 0.4, 0.2, 0.5], [0.1, 0.22, -0.06, 0.02]], '#ff9cc4', '#ff6ba6'); bowAt(c, r, 0, 0, 0.42, '#ffb6d5', '#ff6ba6'); c.restore(); },
    halo: (c, r, t) => { const y = -1.3 + Math.sin(t * 2) * 0.06; c.beginPath(); c.ellipse(0, y * r, r * 0.55, r * 0.16, 0, 0, TAU); c.shadowColor = '#ffe680'; c.shadowBlur = 16; c.strokeStyle = '#ffd95a'; c.lineWidth = r * 0.14; c.stroke(); c.shadowBlur = 0; c.strokeStyle = '#fff7c4'; c.lineWidth = r * 0.05; c.stroke();
      for (const d of [-1, 1]) { const f = Math.sin(t * 5) * 0.12; shape(c, r, [[d * 0.92, 0.0], [d * 1.25, -0.6 - f, d * 1.68, -0.38 - f], [d * 1.45, -0.26, d * 1.56, -0.08 - f * 0.5], [d * 1.3, -0.04, d * 1.36, 0.14], [d * 1.1, 0.28, d * 0.92, 0.16]], '#ffffff', '#dfeeff'); } twinkle(c, r, -0.72, y - 0.14, t); twinkle(c, r, 0.74, y + 0.04, t + 1.7); },
    sprout: (c, r, t) => { const s = Math.sin(t * 2.4) * 0.08; c.beginPath(); c.moveTo(0, -r * 0.84); c.quadraticCurveTo(s * 0.3 * r, -r * 1.1, s * r, -r * 1.3); c.strokeStyle = INK; c.lineWidth = r * 0.14; c.lineCap = 'round'; c.stroke(); c.strokeStyle = '#6fd673'; c.lineWidth = r * 0.07; c.stroke();
      for (const d of [-1, 1]) { shape(c, r, [[s, -1.3], [s + d * 0.2, -1.66, s + d * 0.58, -1.52], [s + d * 0.4, -1.18, s, -1.3]], '#c4f7a6', '#63cf72'); shine(c, r, s + d * 0.3, -1.45, 0.08, d * -0.5); } flower(c, r, s, -1.36, 0.08, '#ffc1dc', t * 0.3); },
    catears: (c, r, t) => { blush(c, r); for (const d of [-1, 1]) { const w = d === 1 ? Math.max(0, Math.sin(t * 3)) * 0.05 : 0; shape(c, r, [[d * 0.22, -0.9], [d * 0.45, -1.4, d * (0.72 + w), -1.5], [d * 0.96, -1.1, d * 0.84, -0.62], [d * 0.55, -0.82, d * 0.22, -0.9]], '#5a4a66', '#3c2f48'); shape(c, r, [[d * 0.42, -0.94], [d * 0.55, -1.24, d * (0.69 + w), -1.32], [d * 0.82, -1.08, d * 0.73, -0.82]], '#ffc9dd', '#ff93ba'); } bowAt(c, r, -0.6, -0.78, 0.18, '#ffb6d5', '#ff6ba6'); },
    bunny: (c, r, t) => { blush(c, r); for (const d of [-1, 1]) { const flop = d === 1 ? 0.45 + Math.sin(t * 2) * 0.08 : -0.1 + Math.sin(t * 2 + 1) * 0.04; c.save(); c.translate(d * r * 0.36, -r * 0.82); c.rotate(flop); oval(c, r, 0, -0.52, 0.21, 0.58, 0, '#ffffff', '#f1e6f2'); oval(c, r, 0, -0.5, 0.1, 0.4, 0, '#ffc9dd', '#ff9dc2'); c.restore(); } flower(c, r, -0.5, -0.84, 0.1, '#bfe4ff', t * 0.4); },
    frog: (c, r, t) => { shape(c, r, [[-0.9, -0.55], [-0.95, -1.3, 0, -1.3], [0.95, -1.3, 0.9, -0.55], [0, -0.92, -0.9, -0.55]], '#b8f09a', '#6fcf6a');
      const blink = Math.sin(t * 0.9) > 0.985; for (const d of [-1, 1]) { oval(c, r, d * 0.48, -1.3, 0.27, 0.27, 0, '#c6f5a8', '#7fd677'); oval(c, r, d * 0.48, -1.3, 0.16, blink ? 0.025 : 0.16, 0, '#ffffff'); if (!blink) { dot(c, d * r * 0.48, -r * 1.29, r * 0.09, INK); dot(c, d * r * 0.48 - r * 0.03, -r * 1.33, r * 0.035, '#ffffff'); } dot(c, d * r * 0.55, -r * 0.93, r * 0.09, '#ff9dbb'); } shine(c, r, -0.2, -1.14, 0.12, -0.2); },
    flowers: (c, r, t) => { c.beginPath(); c.arc(0, -r * 0.05, r * 0.98, Math.PI * 1.18, Math.PI * 1.82); c.strokeStyle = '#5fbf6a'; c.lineWidth = r * 0.09; c.lineCap = 'round'; c.stroke();
      ['#ffb6d5', '#fff3a6', '#d9c2ff', '#ffffff', '#bfe4ff'].forEach((col, i) => { const a = Math.PI * (1.2 + i * 0.15), x = Math.cos(a) * 0.98, y = -0.05 + Math.sin(a) * 0.98; oval(c, r, x + 0.12, y - 0.1, 0.12, 0.06, -0.6, '#a6e59a', '#6cc870'); flower(c, r, x, y, i === 2 ? 0.14 : 0.11, col, t * 0.25 + i); }); },
    strawberry: (c, r, t) => { shape(c, r, [[-0.82, -0.66], [-0.95, -1.32, -0.15, -1.38], [0.85, -1.45, 0.82, -0.66], [0, -0.92, -0.82, -0.66]], '#ff8d9d', '#f2506c');
      for (const [x, y] of [[-0.5, -0.98], [-0.18, -1.2], [0.2, -1.06], [0.52, -0.95], [0.3, -1.26], [-0.08, -0.96]]) oval(c, r, x, y, 0.035, 0.055, 0, '#ffef9e');
      for (const a of [-2.3, -1.75, -1.2, -0.65]) oval(c, r, Math.cos(a) * 0.17 - 0.02, -1.36 + Math.sin(a) * 0.08, 0.17, 0.07, a, '#a6e59a', '#4fb862'); oval(c, r, 0.0, -1.5 + Math.sin(t * 3) * 0.015, 0.05, 0.11, 0.3, '#7acb6c'); shine(c, r, -0.48, -1.14, 0.13); },
    nightcap: (c, r, t) => { const s = Math.sin(t * 1.6) * 0.07; shape(c, r, [[-0.72, -0.7], [-0.5, -1.55, 0.25, -1.45], [1.05, -1.42, 1.22 + s, -0.62], [0.85, -0.98, 0.7, -0.72], [0, -0.96, -0.72, -0.7]], '#bcd4ff', '#86a8f2'); starPath(c, -r * 0.18, -r * 1.12, r * 0.11, '#fff6b0', 0.2); starPath(c, r * 0.42, -r * 1.18, r * 0.08, '#fff6b0', -0.3);
      oval(c, r, 0, -0.74, 0.8, 0.15, 0, '#ffffff', '#e8eefc'); oval(c, r, 1.24 + s, -0.56, 0.16, 0.16, 0, '#ffffff', '#dfe8ff'); const u = (t * 0.45) % 1; c.globalAlpha = 1 - u; c.fillStyle = '#ffffff'; c.font = `bold ${r * (0.25 + u * 0.3)}px sans-serif`; c.fillText('z', -r * (1.0 + u * 0.35), -r * (0.8 + u * 0.9)); c.globalAlpha = 1; },
    chef: (c, r, t) => { for (const [x, y, s] of [[-0.42, -1.3, 0.34], [0.42, -1.3, 0.34], [0, -1.5, 0.42]]) oval(c, r, x, y + Math.sin(t * 2 + x * 4) * 0.015, s, s, 0, '#ffffff', '#eef0fa'); shape(c, r, [[-0.56, -1.22], [0.56, -1.22], [0.52, -0.8], [0, -0.68, -0.52, -0.8]], '#ffffff', '#e7eaf6'); heart(c, 0, -r * 0.98, r * 0.11, '#ff7fae'); blush(c, r); },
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
    wear(c, name, r, t) { HATS[name]?.(c, r, t); },     // one outfit on any canvas, centred at 0,0
    set(o) { if (o.hat !== undefined) state.hat = o.hat || 'none'; if (o.aura !== undefined) state.aura = o.aura || 'none'; },
    trick: play,
    timer(minutes) { state.timer = minutes > 0 ? { total: minutes * 60, end: Date.now() + minutes * 60000 } : null; },
    get state() { return { ...state }; },
  };
  const start = () => { back = layer(0); front = layer(40); bx = back.getContext('2d'); fx = front.getContext('2d'); requestAnimationFrame(frame); };
  if (document.body) start(); else addEventListener('DOMContentLoaded', start);
})();
