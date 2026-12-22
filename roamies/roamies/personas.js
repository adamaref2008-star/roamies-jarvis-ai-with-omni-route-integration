// Original drawn looks for the assistants: EV (a violet sphere of light points), Friday (an amber
// voice ring), and two extra styles, Comet and Crystal. Same interface as jarvis.js.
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
      for (let i = 0; i < 110; i++) {
        const y = 1 - ((i + 0.5) / 110) * 2, q = Math.sqrt(1 - y * y), a = i * 2.399963 + t * 0.7;
        const z = Math.sin(a) * q, s = 1 + v * 0.22 * Math.sin(y * 7 + t * 6);
        c.globalAlpha = 0.25 + 0.75 * ((z + 1) / 2);
        c.beginPath(); c.arc(Math.cos(a) * q * r * s, y * r * s, r * (0.025 + 0.035 * ((z + 1) / 2)), 0, TAU); c.fillStyle = y < 0 ? '#7ad7ff' : '#f08bff'; c.fill();
      }
      c.globalAlpha = 1; glow(c, r * (0.55 + v * 0.4), '#ffc9f6');
    },
    friday(c, r, t, v) {
      glow(c, r * 1.45, '#ff8a00');
      for (let i = 0; i < 40; i++) {
        const a = (i / 40) * TAU, w = 0.5 + 0.5 * Math.sin(i * 1.3 + t * 6) * Math.sin(i * 0.4 - t * 2), len = r * (0.08 + w * (0.08 + v * 0.34));
        c.beginPath(); c.moveTo(Math.cos(a) * r * 0.68, Math.sin(a) * r * 0.68); c.lineTo(Math.cos(a) * (r * 0.68 + len), Math.sin(a) * (r * 0.68 + len)); stroke(c, '#ffb445', r * 0.055);
      }
      for (const h of [0, Math.PI]) { c.beginPath(); c.arc(0, 0, r * 1.2, t * 0.8 + h, t * 0.8 + h + 1.6); stroke(c, '#ffd9a0', r * 0.06); }
      c.beginPath(); c.arc(0, 0, r * (0.34 + v * 0.1), 0, TAU); c.fillStyle = '#ffc266'; c.fill();
      c.beginPath(); c.arc(0, 0, r * 0.17, 0, TAU); c.fillStyle = '#fff6e6'; c.fill();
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
