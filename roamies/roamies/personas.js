// Original drawn looks for the assistants: Nova (a violet face with round eyes), Friday (an amber
// angular face), and two extra styles, Comet and Crystal. Same interface as jarvis.js.
(() => {
  const R = window.Roamie, TAU = Math.PI * 2;
  R.people = R.people || {};
  const energy = (st) => st.voice ?? (st.mode === 'talk' ? 0.5 + 0.35 * Math.abs(Math.sin(st.t * 11)) : st.mode === 'listen' ? st.heard ?? 0.45 : st.mode === 'think' ? 0.3 : 0.1);
  const poly = (c, n, r, a = 0) => { c.beginPath(); for (let i = 0; i < n; i++) { const q = a + (i / n) * TAU; i ? c.lineTo(Math.cos(q) * r, Math.sin(q) * r) : c.moveTo(Math.cos(q) * r, Math.sin(q) * r); } c.closePath(); };
  const glow = (c, r, col) => { const g = c.createRadialGradient(0, 0, 0, 0, 0, r); g.addColorStop(0, col + 'cc'); g.addColorStop(1, col + '00'); c.fillStyle = g; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.fill(); };
  const stroke = (c, col, w) => { c.strokeStyle = col; c.lineWidth = w; c.stroke(); };
  const star = (c, outer, inner, points, a) => { c.beginPath(); for (let i = 0; i < points * 2; i++) { const q = a + (i / (points * 2)) * TAU, r = i % 2 ? inner : outer * (i % 4 ? 0.66 : 1); i ? c.lineTo(Math.cos(q) * r, Math.sin(q) * r) : c.moveTo(Math.cos(q) * r, Math.sin(q) * r); } c.closePath(); };

  const art = {
    nova(c, r, t, v) {
      glow(c, r * 1.45, '#e45cff');
      c.save(); c.rotate(0.4); c.beginPath(); c.ellipse(0, 0, r * 1.25, r * 0.42, 0, 0, TAU); stroke(c, '#7ad7ff', r * 0.045); c.restore();
      c.beginPath(); c.ellipse(0, 0, r * 0.86, r * 0.82, 0, 0, TAU); c.fillStyle = '#2a0b3a'; c.fill(); stroke(c, '#e45cff', r * 0.07);
      const open = (t % 4.3) < 0.18 ? 0.15 : 1;
      for (const s of [-1, 1]) {
        c.beginPath(); c.ellipse(s * r * 0.33, -r * 0.08, r * 0.21, r * 0.25 * open, 0, 0, TAU); c.fillStyle = '#fdf2ff'; c.fill();
        c.beginPath(); c.ellipse(s * r * 0.33, -r * 0.06, r * 0.11, r * 0.13 * open, 0, 0, TAU); c.fillStyle = '#7a1fa0'; c.fill();
      }
      c.beginPath(); c.moveTo(-r * 0.22, r * 0.34); c.quadraticCurveTo(0, r * (0.46 + v * 0.3), r * 0.22, r * 0.34); stroke(c, '#ffc9f6', r * 0.07);
      star(c, r * 0.17, r * 0.05, 4, 0); c.save(); c.translate(0, -r * 0.55); star(c, r * 0.16, r * 0.05, 4, -Math.PI / 2); c.fillStyle = '#ffffff'; c.fill(); c.restore();
    },
    friday(c, r, t, v) {
      glow(c, r * 1.45, '#ff8a00');
      poly(c, 6, r * 1.14, t * 0.4); stroke(c, '#ff9d2e', r * 0.04);
      c.beginPath(); [[-0.52, -0.76], [0.52, -0.76], [0.8, -0.3], [0.68, 0.4], [0.26, 0.82], [-0.26, 0.82], [-0.68, 0.4], [-0.8, -0.3]].forEach(([x, y], i) => (i ? c.lineTo(x * r, y * r) : c.moveTo(x * r, y * r))); c.closePath();
      c.fillStyle = '#2a1403'; c.fill(); stroke(c, '#ffb445', r * 0.07);
      const open = (t % 3.9) < 0.18 ? 0.15 : 1;
      for (const s of [-1, 1]) { c.beginPath(); c.moveTo(s * r * 0.12, -r * 0.08); c.lineTo(s * r * 0.58, -r * (0.08 + 0.2 * open)); c.lineTo(s * r * 0.5, -r * (0.08 - 0.1 * open)); c.lineTo(s * r * 0.2, -r * (0.08 - 0.12 * open)); c.closePath(); c.fillStyle = '#fff6e6'; c.fill(); }
      c.beginPath(); for (let i = 0; i <= 16; i++) { const x = -r * 0.32 + (i / 16) * r * 0.64, y = r * 0.4 + Math.sin(i * 1.4 + t * 14) * v * r * 0.14; i ? c.lineTo(x, y) : c.moveTo(x, y); } stroke(c, '#ffd9a0', r * 0.06);
    },
    comet(c, r, t, v) {
      glow(c, r * 1.4, '#19c3ff');
      for (let i = 16; i > 0; i--) {
        const a = t * 2.4 - i * 0.17;
        c.globalAlpha = 1 - i / 18;
        c.beginPath(); c.arc(Math.cos(a) * r * 0.8, Math.sin(a) * r * 0.8, r * 0.2 * (1 - i / 20), 0, TAU); c.fillStyle = '#7fe7ff'; c.fill();
      }
      c.globalAlpha = 1; glow(c, r * (0.6 + v * 0.3), '#bff4ff');
      c.beginPath(); c.arc(0, 0, r * (0.26 + v * 0.1), 0, TAU); c.fillStyle = '#f4feff'; c.fill();
    },
    crystal(c, r, t, v) {
      glow(c, r * 1.4, '#22d99a');
      const w = Math.cos(t * 0.9) * r * 0.62, top = -r * (1 + v * 0.08), bot = r * (1 + v * 0.08);
      const face = (x0, x1, col) => { c.beginPath(); c.moveTo(0, top); c.lineTo(x0, 0); c.lineTo(x1, 0); c.closePath(); c.fillStyle = col; c.fill(); c.beginPath(); c.moveTo(0, bot); c.lineTo(x0, 0); c.lineTo(x1, 0); c.closePath(); c.fillStyle = col; c.globalAlpha = 0.7; c.fill(); c.globalAlpha = 1; };
      face(-r * 0.66, w, '#3fe6ac'); face(w, r * 0.66, '#139a70');
      c.beginPath(); c.moveTo(0, top); c.lineTo(r * 0.66, 0); c.lineTo(0, bot); c.lineTo(-r * 0.66, 0); c.closePath(); stroke(c, '#d6fff0', r * 0.05);
      glow(c, r * (0.3 + v * 0.35), '#eafff6');
    },
  };
  const DOT = { nova: 4, friday: 3, comet: 2, crystal: 3 };
  for (const [name, draw] of Object.entries(art)) {
    const paint = (k, cx, cy, rad, st) => {
      if (k.ctx) {
        const c = k.ctx; c.save(); c.translate(cx, cy); c.lineJoin = 'round';
        draw(c, rad * 0.86, st.reduced ? 0 : st.t, energy(st), st); c.restore(); return;
      }
      for (let y = -rad; y <= rad; y++) for (let x = -rad; x <= rad; x++) {   // grid fallback
        const d = Math.hypot(x, y) / rad;
        if (d < 0.35 || (d > 0.85 && d < 1)) k.put(cx + x, cy + y, d < 0.35 ? k.L : DOT[name]);
      }
    };
    R.people[name] = { body: paint, cursor: (k, cx, cy, hx, hy, st) => paint(k, k.ctx ? cx + 4 : cx, k.ctx ? cy + 4 : cy, k.ctx ? 13 : 5, st) };
  }
})();
