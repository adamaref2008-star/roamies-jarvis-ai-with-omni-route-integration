// Original drawn looks for the assistants: Great Sage (a gold star in violet rune rings), Friday (an amber
// hex core with satellites), and two extra styles, Comet and Crystal. Same interface as jarvis.js.
(() => {
  const R = window.Roamie, TAU = Math.PI * 2;
  R.people = R.people || {};
  const energy = (st) => st.voice ?? (st.mode === 'talk' ? 0.5 + 0.35 * Math.abs(Math.sin(st.t * 11)) : st.mode === 'listen' ? st.heard ?? 0.45 : st.mode === 'think' ? 0.3 : 0.1);
  const poly = (c, n, r, a = 0) => { c.beginPath(); for (let i = 0; i < n; i++) { const q = a + (i / n) * TAU; i ? c.lineTo(Math.cos(q) * r, Math.sin(q) * r) : c.moveTo(Math.cos(q) * r, Math.sin(q) * r); } c.closePath(); };
  const glow = (c, r, col) => { const g = c.createRadialGradient(0, 0, 0, 0, 0, r); g.addColorStop(0, col + 'cc'); g.addColorStop(1, col + '00'); c.fillStyle = g; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.fill(); };
  const stroke = (c, col, w) => { c.strokeStyle = col; c.lineWidth = w; c.stroke(); };
  const star = (c, outer, inner, points, a) => { c.beginPath(); for (let i = 0; i < points * 2; i++) { const q = a + (i / (points * 2)) * TAU, r = i % 2 ? inner : outer * (i % 4 ? 0.66 : 1); i ? c.lineTo(Math.cos(q) * r, Math.sin(q) * r) : c.moveTo(Math.cos(q) * r, Math.sin(q) * r); } c.closePath(); };

  const art = {
    sage(c, r, t, v, st) {
      const spin = st.mode === 'think' ? t * 2.2 : t * 0.45;
      glow(c, r * 1.5, '#7b4dff');
      for (let i = 0; i < 2; i++) {                                   // two tilted rune rings
        c.save(); c.rotate(i ? -0.55 : 0.55); c.scale(1, 0.38);
        c.beginPath(); c.arc(0, 0, r * 1.05, 0, TAU); stroke(c, '#c9b0ff', r * 0.045);
        for (let k = 0; k < 14; k++) {
          const a = (k / 14) * TAU + spin * (i ? -1 : 1), x = Math.cos(a) * r * 1.05, y = Math.sin(a) * r * 1.05;
          c.fillStyle = k % 3 ? '#e9dcff' : '#ffd66b';
          c.fillRect(x - r * 0.045, y - r * 0.09, r * 0.09, r * (k % 3 ? 0.14 : 0.22));
        }
        c.restore();
      }
      glow(c, r * (0.75 + v * 0.35), '#ffd66b');
      star(c, r * (0.66 + v * 0.14), r * 0.17, 8, spin * 0.35); c.fillStyle = '#ffe9a8'; c.fill(); stroke(c, '#ffc83d', r * 0.035);
      c.beginPath(); c.arc(0, 0, r * (0.11 + v * 0.05), 0, TAU); c.fillStyle = '#ffffff'; c.fill();
      for (let k = 0; k < 6; k++) {                                   // motes of thought
        const a = -spin * 0.8 + (k / 6) * TAU, d = r * (1.22 + 0.08 * Math.sin(t * 2 + k));
        c.beginPath(); c.arc(Math.cos(a) * d, Math.sin(a) * d * 0.9, r * 0.035, 0, TAU); c.fillStyle = '#d8c6ff'; c.fill();
      }
    },
    friday(c, r, t, v, st) {
      const spin = st.mode === 'think' ? t * 2.6 : t * 0.6;
      glow(c, r * 1.45, '#ff8a00');
      poly(c, 6, r, spin * 0.25); stroke(c, '#ffb445', r * 0.07);
      poly(c, 6, r * 0.78, -spin * 0.4); stroke(c, '#ff7a1a', r * 0.035);
      for (let k = 0; k < 18; k++) {                                  // voice bars round the core
        const a = (k / 18) * TAU, len = r * (0.06 + v * 0.26 * Math.abs(Math.sin(t * 9 + k * 1.7)));
        c.beginPath(); c.moveTo(Math.cos(a) * r * 0.42, Math.sin(a) * r * 0.42);
        c.lineTo(Math.cos(a) * (r * 0.42 + len), Math.sin(a) * (r * 0.42 + len)); stroke(c, '#ffd9a0', r * 0.05);
      }
      poly(c, 6, r * (0.3 + v * 0.07), Math.PI / 6); c.fillStyle = '#ffc266'; c.fill();
      c.beginPath(); c.arc(0, 0, r * 0.12, 0, TAU); c.fillStyle = '#fff6e6'; c.fill();
      for (let k = 0; k < 3; k++) {                                   // three satellites
        const a = spin + (k / 3) * TAU, x = Math.cos(a) * r * 1.2, y = Math.sin(a) * r * 1.2;
        c.save(); c.translate(x, y); c.rotate(a); poly(c, 3, r * 0.11); c.fillStyle = '#ffd08a'; c.fill(); c.restore();
      }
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
  const DOT = { sage: 4, friday: 3, comet: 2, crystal: 3 };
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
